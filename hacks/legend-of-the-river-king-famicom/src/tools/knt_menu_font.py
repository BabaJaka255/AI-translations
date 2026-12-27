"""Compact words for the FC menus. Each menu tile still occupies one byte.

The list cursor, quantities, fishing hints and logic all use the old grid.
Pre-render a few words in a narrow hand so the game needs no new drawing
code. Keep the normal 'S' in Sweet Potato for the food dispatcher.
"""
from knt_font import CODES

# Each digit gives the bits in one scanline of a 4 x 8 glyph. The narrow
# letters and the two wider letters have their own widths below.
FONT = {
    "B": "e99e99e0", "E": "f88e88f0", "H": "999f9990", "K": "99ace990",
    "P": "e99e8880", "S": "788619e0",
    "a": "00617970", "d": "11799970", "e": "0069f870",
    "g": "00799196", "h": "88e99990", "i": "20222220", "k": "889aca90",
    "l": "44444460", "n": "00e99990", "o": "00699960", "r": "00ac8880",
    "s": "007861e0", "t": "04f44430", "u": "00999970",
}
BITS = {c: [format(int(d, 16), "04b") for d in rows] for c, rows in FONT.items()}
BITS["i"] = ["1" if d == "2" else "0" for d in FONT["i"]]
BITS["l"] = [row[1:3] for row in BITS["l"]]
BITS["r"] = [row[:3] for row in BITS["r"]]
BITS["m"] = ["00000", "00000", "11010", "10101", "10101", "10101", "10101", "00000"]
BITS["w"] = ["00000", "00000", "10001", "10001", "10101", "10101", "01010", "00000"]

# Unused glyphs on the text page. Leave the frame, cm, yen, digits and
# asterisk tiles, and the two diacritic codes, alone.
SLOTS = (*range(0x51, 0x60), *range(0x64, 0x69), *range(0x6A, 0x70),
         0x74, *range(0x76, 0x80))


def make():
    tiles = {}

    def part(word, count=3, left=0, spacing=1):
        rows = []
        for y in range(8):
            bits = "0" * left + ("0" * spacing).join(BITS[c][y] for c in word)
            if len(bits) > count * 8:
                raise ValueError(f"{word} too wide for {count} tiles")
            rows.append(bits.ljust(count * 8, "0"))
        codes = bytearray()
        for x in range(0, count * 8, 8):
            code = SLOTS[len(tiles)]
            if code in CODES.values():
                raise ValueError(f"menu letter conflicts with font tile {code:02X}")
            tiles[code] = bytes(int(row[x:x+8], 2) for row in rows) * 2
            codes.append(code)
        return bytes(codes)

    bait = part("Bait", left=3)
    king = part("King", left=2, spacing=2)
    worm = part("worm", left=1)
    words = {
        "Stream Bug": part("Stream", 4, 1) + part("Bug", 2, 1),
        "Paste Bait": part("Paste") + bait,
        "Earthworm": part("Earth", left=1) + worm,
        "Bloodworm": part("Blood", left=2) + worm,
        "King Hook": king + part("Hook", left=3),
        "King Bait": king + bait,
        "Sweet Potato": bytes([CODES["S"]]) + part("weet", 4, 1, 3) + part("Potato", 4, 1),
        "Creel": bytes([CODES["C"], CODES["r"]]) + part("eel", 2, 1, 2),
    }
    return tiles, words


TILES, WORDS = make()


def apply(rom, page):
    for code, pixels in TILES.items():
        offset = page + 16 * code
        rom[offset:offset + 16] = pixels
