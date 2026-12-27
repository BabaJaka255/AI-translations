"""Physical text slots in the first copy of the CD data, without sector headers."""
from pathlib import Path
import json

import english_font as ef
from encode import encode
from tr_main import DIALOGUE

ROOT = Path(__file__).resolve().parents[1]
INTRO = {58 * 2048 + addr - 0xA000: i for i, (addr, _) in enumerate(ef.INTRO)}
# Each counterattack needs one more cell. The preceding escape line has
# two cells to spare. The only pointers to these strings are the two stubs.
COUNTERS = {0xBE79: (22, 0x8BFF), 0xFE60: (30, 0x8BE4)}
ANIMAL_TABLES = (0x35D4, 0x1F886)
ANIMAL_SIZE = 0xF2
ENDING_BLANK = 0x36DB9


def manifest():
    return json.loads((ROOT / 'out' / 'script.json').read_text(encoding='utf8'))


def slot(item):
    """Return (new payload offset, allocated size) for an ordinary string."""
    p, n = item['off'], item['size']
    if p in INTRO:
        return ef.HOUSE * 2048 + ef.OPENING - 0x6000 + INTRO[p] * ef.INTRO_SIZE, ef.INTRO_SIZE
    if p in COUNTERS:
        return p - 2, n + 2
    if p + n in COUNTERS:
        return p, n - 2
    if p < ENDING_BLANK < p + n:
        return p, ENDING_BLANK - p
    return p, n


def dialogue(items):
    for item in items:
        en = DIALOGUE.get(item['jp'])
        if en is None:
            continue
        p, n = slot(item)
        data = encode(en, reflow=not en.startswith(' '))
        if len(data) > n:
            raise ValueError(f"String {item['id']} uses {len(data)} bytes in a {n}-byte slot: {en}")
        yield item, p, n, data


def move_counters(track):
    for old, (sector, site) in COUNTERS.items():
        addr = old - sector * 2048 + 0x8000
        assert track.read(sector + 1, site & 2047, 4) == bytes([0xA2, addr >> 8, 0xA0, addr & 255])
        track.write(sector, site - 0x8000 + 3, bytes([(addr - 2) & 255]))
