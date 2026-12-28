"""Audit a raw Japanese Track 02 against the built English Track 02."""
from collections import Counter
from pathlib import Path
import re
import sys

import catch_names as catches
import fish_guide as guide
import text_slots as slots
from cdsector import mode1
from check_tr import check as catalog
from encode import encode
from kslib import parse
from menu_font import columns
from references import immediate
from templates import find_labels
from track import check, payload, RAW, PREGAP, COPY2, SIZE
from tr_main import ANIMALS, FIXED
from tr_menus import LABELS
import verify_cpu


def sectors(a, b):
    check(a)
    assert len(b) == SIZE
    changed = []
    for n in range(len(a) // RAW):
        old, new = (data[n*RAW:(n+1)*RAW] for data in (a, b))
        if old == new:
            continue
        s = n - PREGAP
        assert 0 <= s < 2 * COPY2
        assert s % COPY2 not in (0, 1, 2, 38)  # IPL, loader and former font overlay
        assert new[:16] == old[:16] and old[15] == 1 and mode1(new) == new, n
        changed.append(s)
    first = [s for s in changed if s < COPY2]
    assert changed == first + [n + COPY2 for n in first]
    jp, en = payload(a), payload(b)
    for s in range(COPY2):
        if s != 2:
            assert en[s*2048:(s+1)*2048] == en[(s+COPY2)*2048:(s+1+COPY2)*2048]
    print(f'{len(changed)} changed sectors with valid headers and EDC/ECC, mirrored in two copies')
    return jp, en


def script(jp, en):
    items = slots.manifest()
    translated = {}
    for it, p, n, data in slots.dialogue(items):
        assert parse(jp, it['off']) == (it['jp'], it['size'])
        assert en[p:p+n] == data.ljust(n, b'\0'), (it['id'], it['jp'])
        translated[it['off']] = p
    for p, (n, text) in FIXED.items():
        assert en[p:p+n] == encode(text, reflow=False).ljust(n, b'\0')
        translated[p] = p
        if 'away' in text:
            assert jp[p-20:p] == en[p-20:p] == b''.join(bytes((0x4F+i, 0x82)) for i in range(10))
    for table in slots.ANIMAL_TABLES:
        for i, name in enumerate(ANIMALS):
            p = table + 25 + en[table+i]
            data = (' ' * (len(name) % 2) + name).encode() + b'\0'
            assert en[p:p+len(data)] == data, name
            assert p+len(data) <= table + 25 + slots.ANIMAL_SIZE
    a, b = list(immediate(jp)), list(immediate(en))
    assert len(a) == len(b) == 482
    refs = Counter(p for _, _, p in a)
    assert all(it['refs'] == refs[it['off']] for it in items)
    retained = []
    for (s, pc, p), (t, at, q) in zip(a, b):
        assert (s, pc) == (t, at)
        if s != 82:
            assert translated[p] == q, (s, pc, p, q)
            continue
        index, rest = divmod(pc-guide.STUBS, 7)
        assert not rest and 0 <= index < 202
        jp_text, length = parse(jp, p)
        text = guide.translate(jp_text, index)
        if text is None:
            assert re.fullmatch(r'(?:[０-９]+|\[V6:C6\])', jp_text), (index, jp_text)
            retained.append(index)
            data = jp[p:p+length]
        else:
            data = guide.enc(text)
        assert en[q:q+len(data)] == data, (index, jp_text, text)
        assert any(lo <= q-82*2048+0x8000 <= hi-len(data) for lo, hi in guide.POOL)
    assert retained == [0] + list(range(121, 150))
    assert len(translated) == 293
    return len(a)


def fish_names(jp, en):
    names = []
    for i in range(59):
        def address(data):
            base = 990*2048 - 0x8000
            p = base + catches.BASE_CODE[i // 12]
            assert data[p] == 0xA2 and data[p+2] == 0xA0
            return base + 256 * data[p+1] + data[p+3] + data[base + catches.OFFS + i]

        p = address(jp)
        raw = jp[p:p+40].split(b'\xd0\xd0')[0]
        original = b''.join(raw[j:j+2][::-1] for j in range(0, len(raw), 2)).decode('cp932')
        name = catches.label(original)
        marker = 0xD0 if i in (5, 12, 28, 36, 57, 58) else 0xD2
        expected = (' ' * (len(name) % 2) + name).encode('ascii') + bytes((marker, 0xD0))
        q = address(en)
        assert en[q:q+len(expected)] == expected, (i, original, name)
        names.append(name)
    return names


def menus(jp, en):
    pool = 36 * 2048 + 16
    hits = Counter()
    for p, b, n, jp_name in find_labels(jp, 0, COPY2 * 2048):
        if p // 2048 not in (9, 19, 20, 21, 27, 28, 29, 65, 66):
            continue
        desired = columns(LABELS[jp_name])
        desired.extend(bytes(16) for _ in range(n - len(desired)))
        for col, pixels in enumerate(desired):
            for half, base in enumerate((p, b)):
                address = base + 2 * col
                original, label = (int.from_bytes(i[address:address+2], 'little') for i in (jp, en))
                assert label >> 12 == original >> 12
                tile = (label & 0xFFF) - 0x700
                assert 0 <= tile < 224
                start = pool + tile*8
                assert en[start:start+8] == pixels[half*8:half*8+8], (jp_name, col, half)
        hits[jp_name] += 1
    assert sum(hits.values()) == 143 and hits.keys() == LABELS.keys()
    return sum(hits.values())


def graphics(jp, en):
    from signs import new_tiles
    from title_sprites import patches
    checked = 0
    for old, new in new_tiles(jp).items():
        for m in re.finditer(re.escape(old), jp):
            start = m.start()
            assert en[start:start+32] == new, hex(start)
            checked += old != new
    assert checked == 96, checked
    # The two tiles of the ornamental 氷 flag belong to the Bay shop, not the inn.
    for tile in (0x686, 0x696):
        p = 602 * 2048 + (tile - 0x600) * 32
        assert en[p:p+32] == jp[p:p+32], hex(p)
    for p, data, _ in patches():
        assert en[p:p+len(data)] == data
    # Only extend the frame rows. Do not modify any artwork or unused
    # illustration slots within the six maps for each page.
    for page, size in enumerate(guide.PAGE_SIZES):
        start = (694 + 32 * page) * 2048
        for pos in range(min(32, 990 - 694 - 32 * page) * 2048):
            card, off = divmod(pos, 512)
            col, row = divmod(off, 32)
            source = start + pos
            if card < size and 8 <= row < 14:
                source += 32 * ({2: 3, 3: 4, 12: 4, 13: 12}.get(col, col) - col)
            assert en[start+pos] == jp[source], (page, card, col, row)


def verify(src, dst):
    original, patched = sectors(Path(src).read_bytes(), Path(dst).read_bytes())
    catalog()
    for copy in range(2):
        lo, hi = copy * COPY2 * 2048, (copy+1) * COPY2 * 2048
        jp, en = original[lo:hi], patched[lo:hi]
        calls = script(jp, en)
        names = fish_names(jp, en)
        labels = menus(jp, en)
        graphics(jp, en)
        print(f'Copy {copy+1}: {calls} print calls, {len(names)} catches, {labels} menu labels, '
              'both animal tables, guide frames, signs and title commands')
    # Both copies were verified identical outside the original IPL difference.
    verify_cpu.verify(jp, en, names)


if __name__ == '__main__':
    verify(*sys.argv[1:])
