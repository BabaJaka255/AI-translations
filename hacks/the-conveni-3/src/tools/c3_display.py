"""Rev 1 display fixes. Offsets refer to SLPM_623.22, not virtual addresses."""
import struct


def clocks(elf):
    # The original uses hour % 12. Keep the game time and AM/PM test intact.
    # Replace the impossible divide-by-zero traps (constant divisor 12)
    # with movz hour, v0, hour after mfhi, while v0 still holds 12.
    def change(off, old, new):
        fmt = '<%dI' % len(old)
        if struct.unpack_from(fmt, elf, off) != old:
            raise ValueError(f'Unexpected clock instructions at {off:#x}')
        struct.pack_into(fmt, elf, off, *new)

    change(0x416c,
           (0x2402000c, 0x50400001, 0x000001cd, 0x92240006, 0x0062001b,
            0x2402ffff, 0xaea40004, 0x00002810),
           (0x2402000c, 0x92240006, 0x0062001b, 0xaea40004, 0x00002810,
            0x0045280a, 0x2402ffff, 0))
    change(0xc884,
           (0x2402000c, 0x2405ffff, 0x0062001b, 0x50400001, 0x000001cd, 0x00002010),
           (0x2402000c, 0x2405ffff, 0x0062001b, 0, 0x00002010, 0x0044200a))
    change(0x4cac0,
           (0x2402000c, 0x3c060042, 0x50400001, 0x000001cd, 0x00a2001b, 0x00001810),
           (0x2402000c, 0x3c060042, 0x00a2001b, 0, 0x00001810, 0x0043180a))


def labels(elf, encode, pairs):
    # The PS2 browser uses native Shift-JIS, not the game's paired glyphs.
    # Preserve the 15-character line boundary, total length and save ID.
    title = 'Ｔｈｅ　Ｃｏｎｖｅｎｉ　３'.ljust(15, '　') + 'Ｏｗｎｅｒ　Ｄａｔａ'.ljust(14, '　')
    for off, jp, data in [
        (0x4238c8, 'ザ・コンビニ３' + '　'*8 + 'あの町を独占せよ　　オーナー', title.encode('cp932')),
        (0x420be8, '県村', encode('Vil.', pairs)),
        (0x425a90, '０万円', encode('¥0', pairs)),
    ]:
        old = jp.encode('cp932')
        if not elf.startswith(old + bytes(1), off) or len(data) > len(old):
            raise ValueError(f'Unexpected display field at {off:#x}')
        elf[off:off+len(old)] = data.ljust(len(old), bytes(1))


def layouts(elf, data):
    """Translate only the two 32-byte name fields in the preset saves."""
    from c3pac import pac_read, pac_build, lzs_decompress, lzs_compress, fix_sum
    import re
    files = pac_read(data)
    if len(files) != 21:
        raise ValueError("Unexpected layout count")
    for i in range(1, len(files)):
        r = bytearray(lzs_decompress(files[i]))
        label = r[0x3016:0x3036].rstrip(bytes(1)).decode('cp932')
        owner = r[0x3036:0x3056].rstrip(bytes(1)).decode('cp932')
        if len(r) != 0x3058 or not re.fullmatch('内装[_　]0[0-4]', label) or owner not in ('', 'ハムスター'):
            raise ValueError(f"Unexpected layout record {i}")
        # Native full-width letters also work when copied into editable fields.
        name = 'Ｌａｙｏｕｔ　０' + chr(0xff10 + int(label[-1]))
        r[0x3016:0x3036] = name.encode('cp932').ljust(32, bytes(1))
        if owner:
            r[0x3036:0x3056] = 'Ｈａｍｓｔｅｒ'.encode('cp932').ljust(32, bytes(1))
        files[i] = lzs_compress(bytes(r))
    first = struct.unpack_from('<I', data, 12)[0]
    new = pac_build(files, first=first, header=data[:first])
    if len(new) != len(data):
        raise ValueError("Layout archive size changed")
    fix_sum(elf, data, new)
    return new
