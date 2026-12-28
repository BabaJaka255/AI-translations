"""Full English Fishing Note headings, including Threespine Stickleback.

$81:D21C counts kana in the Japanese name and indexes a centering table for
1..8 full-width glyphs. The game then uploads 16 columns from $7F:F000.
Keep both original VRAM pages and the transfer size. Replace the staging
step with pre-rendered 128x16 strips in the same font as the menus.
"""
import labels
from lzss import lo

BANK = 0x33
WIDTH = 128
STRIDE = 0x200


def title_pixels(text, span=WIDTH):
    if not text or any(not 32 <= ord(ch) <= 126 for ch in text):
        raise ValueError(f'Heading contains unsupported text: {text!r}')
    letters = []
    for ch in text:
        width, points = labels.glyph(ch)
        letters.append([sum(1 << y for x, y in points if x == col) for col in range(width)])
    length = sum(map(len, letters)) + len(letters) - 1
    # For the longest name, collapse repeated columns in wide letters.
    # Preserve stems, whitespace between characters and the full cap height.
    if length > span:
        for columns in letters:
            if len(columns) < 6:
                continue
            for i in range(1, len(columns)-1):
                if columns[i] == columns[i-1]:
                    del columns[i]
                    length -= 1
                    break
            if length <= span:
                break
    if length > span or not text.strip():
        raise ValueError(f'Heading does not fit ({length} pixels): {text!r}')
    pixels = [0] * ((span - length) // 2)
    for columns in letters:
        pixels.extend(columns)
        pixels.append(0)
    return pixels[:span] + [0] * max(0, span-len(pixels))


def strip(text, span=WIDTH):
    pixels = title_pixels(text, span)
    out = bytearray()
    for half in (0, 8):
        for x in range(0, span, 8):
            for y in range(half, half + 8):
                out.extend((255, sum(((pixels[x+i] >> y) & 1) << (7-i) for i in range(8))))
    assert len(out) == span * 4
    return out


def apply(rom, orig, names):
    offset = lo(BANK, 0x8000)
    # The game uses one-based fish IDs. Slot 67 is empty, 68..73 are other catches.
    assert len(names) == 73 and names[66] is None
    for i, name in enumerate(names):
        if name is None:
            continue
        start = offset + STRIDE*i
        assert rom[start:start+STRIDE] == b'\xff' * STRIDE
        rom[start:start+STRIDE] = strip(name)

    # $42 = $8000 + ((fish ID - 1) & 63) * $200. CMP supplies the carry
    # for the bank select. Each DMA stays entirely inside a LoROM bank.
    assert orig[0xD212:0xD21C] == bytes.fromhex('ad0a12850aa90500850c')
    assert orig[0xD242:0xD249] == bytes.fromhex('af8a2a7f290100')
    code = bytes.fromhex(
        'ad e8 11 3a 29 3f 00 eb 0a 09 00 80 85 42 '  # LDA $11E8 ... STA $42
        'ad e8 11 c9 41 00 a9 33 00 69 00 00 85 44 '  # select $33 / $34
        '4c 42 d2')                                     # original page selection
    rom[0xD212:0xD212+len(code)] = code
    assert orig[0xD257:0xD261] == bytes.fromhex('a900f08542a97f008544')
    rom[0xD257:0xD259] = b'\x80\x08'                   # retain our DMA source
