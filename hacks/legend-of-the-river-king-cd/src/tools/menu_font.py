"""Fit the long English labels without moving the cursor or number fields.

A label is a sequence of pairs of 8x8 tiles. Identical tiles share a slot,
including the empty halves and repeated strokes. Stay below the 32 tiles
used by the original battle loader.
"""
from english_font import FONT, MENU_SLOTS

# Whole-label strips, counted in 8px columns. The shop and inventory use the
# same strips even when the shop would have an extra column free.
WIDTHS = {'Bread': 4, 'Candy': 4, 'Compass': 6, 'Creel': 4, 'Fireworks': 6,
          'Glasses': 6, 'King Bait': 6, 'King Hook': 6, 'King Rod': 6,
          'Bloodworm': 6, 'Earthworm': 7, 'Paste Bait': 7, 'Stream Bug': 7,
          'Potato': 4, 'Bamboo Rod': 7, 'Rice Cake': 6}

# Narrow forms for the existing font. Rows are bit masks, aligned to the
# regular capitals, lowercase, ascenders and descenders.
NARROW = {
    'A': (5, 4, [4, 4, 10, 10, 17, 17, 31, 17, 17, 17]),
    'B': (5, 4, [30, 17, 17, 17, 30, 17, 17, 17, 17, 30]),
    'C': (5, 4, [14, 17, 17, 16, 16, 16, 16, 17, 17, 14]),
    'E': (5, 4, [31, 16, 16, 16, 30, 16, 16, 16, 16, 31]),
    'P': (5, 4, [30, 17, 17, 17, 30, 16, 16, 16, 16, 16]),
    'S': (5, 4, [14, 17, 16, 16, 14, 1, 1, 1, 17, 14]),
    'F': (4, 4, [15, 8, 8, 8, 14, 8, 8, 8, 8, 8]),
    'G': (5, 4, [14, 17, 16, 16, 16, 23, 17, 17, 17, 14]),
    'H': (5, 4, [17, 17, 17, 17, 31, 17, 17, 17, 17, 17]),
    'K': (5, 4, [17, 17, 18, 20, 24, 24, 20, 18, 17, 17]),
    'R': (5, 4, [30, 17, 17, 17, 30, 20, 18, 18, 17, 17]),
    'c': (4, 6, [7, 8, 8, 8, 8, 8, 8, 7]),
    'a': (5, 6, [14, 17, 1, 15, 17, 17, 19, 13]),
    'd': (5, 3, [1, 1, 1, 13, 19, 17, 17, 17, 17, 19, 13]),
    'e': (5, 6, [14, 17, 17, 31, 16, 16, 17, 14]),
    'g': (5, 6, [13, 19, 17, 17, 17, 19, 13, 1, 1, 14]),
    'h': (5, 3, [16, 16, 16, 22, 25, 17, 17, 17, 17, 17, 17]),
    'u': (5, 6, [17, 17, 17, 17, 17, 17, 19, 13]),
    'b': (5, 3, [16, 16, 16, 22, 25, 17, 17, 17, 17, 25, 22]),
    'i': (2, 4, [2, 0, 2, 2, 2, 2, 2, 2, 2, 3]),
    'k': (4, 3, [8, 8, 8, 9, 10, 12, 12, 10, 9, 9, 9]),
    'l': (3, 3, [6, 2, 2, 2, 2, 2, 2, 2, 2, 2, 7]),
    'm': (7, 6, [118, 73, 73, 73, 73, 73, 73, 73]),
    'n': (5, 6, [22, 25, 17, 17, 17, 17, 17, 17]),
    'o': (5, 6, [14, 17, 17, 17, 17, 17, 17, 14]),
    'p': (5, 6, [22, 25, 17, 17, 17, 17, 25, 22, 16, 16]),
    'r': (4, 6, [11, 12, 8, 8, 8, 8, 8, 8]),
    's': (5, 6, [14, 17, 16, 12, 2, 1, 17, 14]),
    't': (4, 4, [4, 4, 15, 4, 4, 4, 4, 4, 4, 3]),
    'w': (6, 6, [33, 33, 33, 33, 45, 45, 45, 18]),
    'y': (5, 6, [17, 17, 17, 17, 17, 19, 13, 1, 1, 14]),
    ' ': (2, 0, []),
}


# Fit Bloodworm in the same six columns as Maggot.
COMPACT = {
    'a': (4, 6, [6, 9, 1, 7, 9, 9, 9, 7]),
    'e': (4, 6, [6, 9, 9, 15, 8, 8, 9, 6]),
    'r': (3, 6, [5, 6, 4, 4, 4, 4, 4, 4]),
    'o': (4, 6, [6, 9, 9, 9, 9, 9, 9, 6]),
    'l': (2, 3, [2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 3]),
    'w': (5, 6, [17, 17, 17, 17, 21, 21, 21, 10]),
    'm': (5, 6, [26, 21, 21, 21, 21, 21, 21, 21]),
}


def strip(text):
    letters = NARROW
    if text in ('Bloodworm', 'Potato', 'Bamboo Rod', 'Stream Bug', 'Earthworm', 'Rice Cake'):
        letters = {**NARROW, **COMPACT}
    cols = WIDTHS[text]
    width = sum(letters[c][0] + 1 for c in text) - 1
    assert width <= 8 * cols, (text, width)
    rows = [0] * 16
    x = (8 * cols - width) // 2
    if text in ('Creel', 'Stream Bug', 'Paste Bait', 'Earthworm'):
        x = 0  # leave a visible gap before the capacity or quantity
        assert width <= 8 * cols - 4, (text, width)
    for c in text:
        w, y, mask = letters[c]
        for i, row in enumerate(mask, y):
            assert 0 <= row < 1 << w
            rows[i] |= row << (8 * cols - x - w)
        x += w + 1
    return [bytes((r >> (8 * k)) & 255 for r in rows) for k in reversed(range(cols))]


def columns(text):
    if text == 'Gear Creel':
        return columns('Gear ') + columns('Creel')
    if text in WIDTHS:
        return strip(text)
    font = FONT.read_bytes()
    return [font[(ord(c)-32)*16:(ord(c)-31)*16] for c in text]


# Item and food selectors read the low byte of the first BAT word at
# $2F00 + the row offset. They do not keep a separate item ID. Keep the
# original bytes except for three tiles that battle overwrites ($E0..$FF).
# $8F means an empty cell to the cursor. Apple and Axe need different IDs
# even though they start with exactly the same bitmap.
SELECTORS = {
    'Bread': 0x88, 'Cake': 0x94, 'Potato': 0xCC, 'Milk': 0x80, 'Candy': 0x9C,
    'Glasses': 0xC0, 'Key': 0xAC, 'Compass': 0xB8, 'Apple': 0xD4,
    'Tub': 0xD5, 'Fireworks': 0xD6, 'Axe': 0xD7,
}


def item_commands(t):
    for addr, old, label in ((0x8444, 0xF0, 'Tub'), (0x844E, 0xE0, 'Fireworks'),
                             (0x8458, 0xEC, 'Axe')):
        assert t.read(10, addr - 0x8000, 3) == bytes((0xC9, old, 0xD0))
        t.write(10, addr - 0x8000 + 1, bytes([SELECTORS[label]]))


class MenuFont:
    def __init__(self, labels):
        self.pixels = bytearray(MENU_SLOTS * 16)
        self.index = {}
        self.slots = {}
        reserved = {0x8F, *SELECTORS.values()}
        assert len(reserved) == len(SELECTORS) + 1 and max(reserved) < 2 * MENU_SLOTS
        self.available = iter(i for i in range(2 * MENU_SLOTS) if i not in reserved)
        for name, tile in SELECTORS.items():
            self.store(tile, columns(name)[0][:8])
        for text in dict.fromkeys([' ', *labels]):
            pairs = [(self.allocate(c[:8]), self.allocate(c[8:])) for c in columns(text)]
            if text in SELECTORS:
                pairs[0] = SELECTORS[text], pairs[0][1]
            self.slots[text] = pairs

    def store(self, tile, data):
        self.index.setdefault(data, tile)
        self.pixels[tile*8:tile*8+8] = data

    def allocate(self, data):
        if data not in self.index:
            index = next(self.available, None)
            if index is None:
                raise ValueError('Menu tile budget exhausted')
            self.store(index, data)
        return self.index[data]

    def tiles(self, text):
        return self.slots[text].copy()
