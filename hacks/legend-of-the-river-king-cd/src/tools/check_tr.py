"""Account for every candidate in out/script.json, including non-dialogue tables.

Run without a disc after editing. verify_release.py also follows pointers and
tests the code against the raw original and the finished track.
"""
from collections import Counter
import re

import fish_guide as guide
import text_slots as slots
from tr_main import DIALOGUE, ANIMALS, FIXED

# Short false positives in the graphics data. Match both address and bytes
# (decoded here), so a new text candidate can never inherit the exemption.
GRAPHICS = {0x850BA: '？？[V1:E4]', 0x1241BA: '崇崇ム'}


def records():
    items = slots.manifest()
    assert len(items) == 516
    assert set(DIALOGUE) <= {it['jp'] for it in items}
    ordinary = {it['off'] for it, _, _, _ in slots.dialogue(items)}
    animals = {}
    for table in slots.ANIMAL_TABLES:
        rows = [it for it in items if table + 25 <= it['off'] < table + 25 + slots.ANIMAL_SIZE]
        assert len(rows) == len(ANIMALS) == 25
        for i, it in enumerate(rows):
            animals[it['off']] = i
    for it in items:
        p, jp = it['off'], it['jp']
        if p in ordinary:
            en = DIALOGUE[jp]
            codes = sorted(re.findall(r'\[(\w+):', jp))
            inserted = sorted(k for k in re.findall(r'\{(\w+)\}', en) if k != 'ZERO')
            assert codes == inserted, (jp, en)
            target, size = slots.slot(it)
            note = f"Moved to {target:06X}" if target != p else ''
            yield it, 'dialogue', en, f'{size} bytes', note
        elif p in animals:
            yield it, 'animal', ANIMALS[animals[p]], 'shared table', 'Inserted by {B1}'
        elif 82 <= it['sector'] <= 85:
            title = 0x2A052 <= p < 0x2A376
            en = guide.translate(jp, 69 if title else None)
            assert en is not None, jp
            width = guide.USE_W if jp in guide.USES else guide.W
            assert len(en) <= width
            yield it, 'guide', en.strip(), f'{width} letters', 'Repacked guide pool'
        elif p + 20 in FIXED and jp.startswith('０１２３４５６７８９'):
            yield it, 'digits + suffix', '0123456789' + FIXED[p+20][1], '10 digits + suffix', 'Full-width digits retained'
        elif GRAPHICS.get(p) == jp:
            assert not it['refs']
            yield it, 'graphics', '', '', 'Tile data that happens to decode as text'
        else:
            raise ValueError(f'Unhandled source at {p:06X}: {jp}')


def check():
    totals = Counter(kind for _, kind, *_ in records())
    assert totals == {'dialogue': 290, 'guide': 172, 'animal': 50, 'digits + suffix': 2, 'graphics': 2}
    print('Catalogued', sum(totals.values()), 'candidates:', dict(totals))
    print('All known slots accounted for. Run verify_release.py for the disc and dynamic checks.')


if __name__ == '__main__':
    check()
