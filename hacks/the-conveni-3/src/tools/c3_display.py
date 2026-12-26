"""Display fixes. Offsets refer to SLPM_623.22, not virtual addresses."""
import struct


def phone(elf):
    """Wait for confirmation after the player picks up the phone."""
    # The ringing timeout at 0x19daa4 still allows missed calls. After
    # answering, v1 is the confirm button. The movz overrides it with 2
    # (auto-dismiss) at 300 frames. Do not use /kB here: this report goes
    # through the half-width converter, not the advisor's script interpreter.
    off = 0x8ebcc
    if struct.unpack_from('<4I', elf, off) != (0x3844012c, 0x00c4180a, 0x10600074, 0xae22000c):
        raise ValueError("Unexpected phone report timer")
    struct.pack_into('<I', elf, off + 4, 0)


def prompts(elf):
    """Use normal glyph advances in the controller bar, including paired letters."""
    # The bar already measures and draws the same string, then restores the
    # font. Forcing every glyph to 20 px drops wide pairs such as "Do" in
    # "Don't format", and adds large gaps between single Latin letters.
    off = 0x51ff0
    if struct.unpack_from('<II', elf, off) != (0x0c06f7ea, 0x24040014):
        raise ValueError("Unexpected button bar spacing call")
    struct.pack_into('<I', elf, off + 4, 0x24040000)  # a0 = 0, normal spacing


def line_breaks(elf, blank):
    """Scan dialog and report strings one byte at a time between commands.

    An English space can occupy one byte. Skipping pairs then misses /n on
    odd offsets and can even step past the final NUL. Slash (0x2F) cannot
    occur in either byte of a Shift-JIS double-byte glyph. The original
    command paths, width calculation and line delimiters are unchanged.
    """
    for off in (0x57d08, 0x57f40, 0x5a7c0):
        # The first two loops already stored a0 in the branch delay slot.
        # The third loop stores it here. Keep the same end-of-line branch
        # and delay slot, terminating the buffer after the one copied byte.
        early = off != 0x5a7c0
        old = (0x92020001, 0x26100002) if early else (0x26100002, 0xa2240000)
        old += (0x92040000, 0xa2220001, 0x10800003, 0xa2200002, 0x1000000a, 0x26310002)
        if struct.unpack_from('<8I', elf, off) != old:
            raise ValueError(f"Unexpected dialog scanner at {off:#x}")
        struct.pack_into('<8I', elf, off,
                         0x26100001, 0 if early else 0xa2240000,  # ++src, store current byte
                         0x92040000, 0,                          # next byte
                         0x10800003, 0xa2200001,                 # end? dst[1] = 0
                         0x1000000a, 0x26310001)                 # loop, ++dst

    # Reports and the single-line scenario summary flatten /n. A new
    # line can also be inserted by the game between two announcements.
    # Map either /n or /N to the two-byte blank in the English font.
    # The copy never grows, including when src and dst are the same.
    off = 0xaf400
    if struct.unpack_from('<14I', elf, off) != (
            0x54470007, 0xa0830000, 0x80a20001, 0x304200df, 0x54460003, 0xa0830000,
            0x10000007, 0x24a50002, 0x24840001, 0x24a50001,
            0x90a20000, 0x24a50001, 0xa0820000, 0x24840001):
        raise ValueError("Unexpected report history scanner")
    struct.pack_into('<I', elf, off, 0x5447000b)         # ordinary byte -> 0x1be430
    struct.pack_into('<I', elf, off + 16, 0x54460007)    # literal slash -> 0x1be430
    struct.pack_into('<8I', elf, off + 24,
                     0x24020000 | (blank >> 8), 0xa0820000,     # high byte
                     0x24020000 | (blank & 255), 0xa0820001,    # low byte
                     0x24840001, 0x24a50001,                    # advance once for '/'
                     0x24840001, 0x24a50001)                    # advance for every byte


def keyboard(elf):
    """Make the Latin alphabet and digits visible when entering a name."""
    # Each row is a category tab (or -1) followed by a pointer to 17
    # characters. Move complete rows so the displayed and typed keys agree.
    # The skip buttons use a separate boundary table with a final sentinel.
    start, jumps = 0x23ebb8, 0x23efe8
    tabs = (0, 7, 14, 23, 26, 33, 59, 86, 100, 105, 117, 122, 126, 132, 134)
    rows = [bytes(elf[i:i + 8]) for i in range(start, start + 26 * 8, 8)]
    if struct.unpack_from('<15H', elf, jumps) != tabs:
        raise ValueError("Unexpected keyboard section boundaries")
    for i, row in enumerate(rows):
        tab, pointer = struct.unpack('<iI', row)
        if tab != (tabs.index(i) if i in tabs else -1) or not 0x532290 <= pointer <= 0x532628:
            raise ValueError(f"Unexpected keyboard row {i}")
    # A-Z, a-z, digits, Greek, Roman numerals, symbols, hiragana, katakana.
    # All kanji pages and all character codes keep their original positions.
    order = [14, 15, 16, 17, 21, 18, 19, 20, 22, 23, 24, 25, *range(14)]
    elf[start:start + 26 * 8] = b''.join(rows[i] for i in order)
    struct.pack_into('<4H', elf, jumps, 0, 9, 12, 19)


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
