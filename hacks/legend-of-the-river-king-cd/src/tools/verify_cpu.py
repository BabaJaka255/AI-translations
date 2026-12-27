"""Regression checks on the built HuC6280 instructions, using cpu6280.

The interpreter models RAM and VDC tile writes, not timing. Gameplay tests
stub drawing and sound. For the message tests run the real dispatcher, names,
line breaks, numbers and arithmetic. Record cells just before drawing. The
two tile writers have separate tests below.
"""
from itertools import product
import re
import unicodedata

from cpu6280 import Machine
from text_slots import dialogue, manifest
from tr_main import DIALOGUE, ANIMALS
from tr_menus import LABELS
from english_font import FONT
from menu_font import MenuFont


def cpu(disc, overlay):
    m = Machine()
    m.mpr = [0xFF, 0xF8, 0x80, 0x81, 0x82, 0x86, 0x87, 0]
    m.mem[0xF8] = bytearray(8192)
    for bank, sector in ((0x82, overlay), (0x86, 58), (0x87, 62)):
        m.mem[bank] = bytearray(disc[sector * 2048:(sector + 4) * 2048])
    return m, m.mem[0xF8]


def run(m, pc, stubs, limit=20000):
    m.pc = pc
    m.s = 255
    m.push(0x3F)
    m.push(0xFE)
    for _ in range(limit):
        if m.pc == 0x3FFF:
            assert m.s == 255, 'unbalanced stack'
            return
        if m.pc in stubs:
            if stubs[m.pc]:
                stubs[m.pc]()
            m.pc = (m.pull() + 256 * m.pull() + 1) & 65535
        else:
            m.step()
    raise AssertionError(f'{pc:#06x} did not return (PC = {m.pc:#06x})')


def digits(n):
    return bytes(map(int, f'{n:05d}'))


def level(disc, sector, pc, base, hp, exp):
    m, r = cpu(disc, sector)
    r[0x7DB] = hp
    r[base:base+5] = digits(exp)
    r[:2] = b'\x5a\xa5'
    printed = []
    run(m, pc, {0xA039: lambda: printed.append(m.zp16(0x12))})
    assert r[base:base+5] == digits(exp)
    return r[0x7DB], len(printed), r[:2]


LEVELS = ((22, 0x9CB9, 0x7F5, 0x9D67), (30, 0x9B9A, 0x7C0, 0x9C4A),
          (990, 0x9AAD, 0x7F5, 0x9B5B))
BONUS = (5, 12, 28, 36, 57)
QUESTS = {2: 0x7DF, 32: 0x7E1, 35: 0x7E0}


def levels(jp, en):
    count = 0
    for sector, pc, base, table in LEVELS:
        p = sector * 2048 + table - 0x8000
        thresholds = jp[p:p + 530]
        assert thresholds == en[p:p + 530] and max(thresholds) <= 9
        assert thresholds[52*5:53*5] == digits(4654)
        assert level(jp, sector, pc, base, 57, 4654)[0] == 57
        assert level(jp, sector, pc, base, 57, 50001)[0] == 58
        for hp in range(5, 111):
            i = 5 * (hp - 5)
            total = int(''.join(map(str, thresholds[i:i+5])))
            for exp in (total-1, total, total+1, 99999):
                up = int(hp < 110 and exp >= total)
                result = level(en, sector, pc, base, hp, exp)
                assert result == (hp+up, 2*up, b'\x5a\xa5'), (sector, hp, exp, result)
                count += 1
    print(f'EXP checks: {count} comparisons including max HP and the former index wrap')


def catch(disc, fish, n, length, cap, initial):
    m, r = cpu(disc, 990)
    r[0x7CB] = n
    r[0x7DE] = cap
    r[0x7E5] = fish // 12 + 1
    r[0x40] = fish % 12
    r[0x6CD] = length
    r[0x780 + fish] = initial
    events = []

    def event():
        events.append(m.pc if m.pc != 0xA039 else m.zp16(0x12))

    run(m, 0x8129, {addr: event for addr in (0x852D, 0xA039, 0x9AE0, 0x9A47, 0x9AAD)})
    return r, events


def catches(jp, en):
    count = 0
    for fish in range(59):
        for cap in (5, 10, 20, 30, 60):
            for n in (0, cap-2, cap-1):
                length = (10, 11, 20, 21, 40, 41, 60, 61)[count % 8]
                initial = 255 if n == 0 else 7
                old, before = catch(jp, fish, n, length, cap, initial)
                r, after = catch(en, fish, n, length, cap, initial)
                assert sum(r[0x7CB:0x7D0]) == n + (fish not in BONUS and fish != 58)
                assert r[0x780 + fish] == (initial if fish == 58 else min(255, initial+1))
                assert (r[0x7E2] == 2) == (fish == 58)
                assert (0x89F9 in after) == (fish not in BONUS and fish != 58)
                assert (0x86F4 in after) == (n == cap-1 and fish not in BONUS and fish != 58)
                assert (0x9AAD in after) == (fish in BONUS)
                for slot, addr in QUESTS.items():
                    assert r[addr] == int(slot == fish)
                    assert old[addr] == int(slot == fish and n < cap-1)
                    old[addr] = r[addr]
                # Compare the original save block and event order except for
                # the three quest fixes and relocated name addresses.
                assert old[0x780:0x800] == r[0x780:0x800], (fish, cap, n)
                if fish != 58:
                    before[1] = after[1]  # pointer to the name
                assert before == after, (fish, before, after)
                count += 1
    print(f'Catch checks: {count} inventory, quest, counter, reward and River King outcomes')


def tidy(text):
    return ' '.join(unicodedata.normalize('NFKC', text).split())


class Window:
    """Record the actual glyph calls and input waits of a two-row window."""
    def __init__(self, disc, previous=0):
        self.m, self.r = cpu(disc, 990)
        self.r[0x7E5] = 1
        self.r[0x90] = previous
        self.rows = {}
        self.waits = []
        # System Card calls, scroll graphics and frame delay.
        self.stubs = dict.fromkeys((0xE05D, 0xE087, 0xE07B, 0xE084, 0xC6B6, 0xC401, 0xB276))
        self.stubs[0xBB87] = self.draw
        self.stubs[0xC2FC] = lambda: self.waits.append(self.r[0x90])

    def draw(self):
        row, x = self.r[0x90], self.r[0x45]
        text = self.rows.setdefault(row, [])
        assert x == len(text) and x < 12, (row, x, self.rows)
        lo, hi = self.r[0x1A:0x1C]
        if hi == 0x82:
            assert 0x4F <= lo <= 0x58, (hi, lo)
            text.append(chr(lo - 0x4F + 48))
        else:
            assert 32 <= lo <= 122 and 32 <= hi <= 122, (hi, lo, self.rows)
            text.append(chr(lo) + chr(hi))

    def call(self, addr):
        run(self.m, addr, self.stubs)
        return tidy(' '.join(''.join(v) for v in self.rows.values()))

    def message(self, data):
        # Exercise the dispatcher even on strings in the unused old banks.
        self.m.mem[0x80] = bytearray(data.ljust(8192, b'\0'))
        self.r[0x12:0x14] = b'\x00\x40'
        return self.call(0xA039)


def messages(en):
    count = 0
    for item, p, n, _ in dialogue(manifest()):
        s = DIALOGUE[item['jp']]
        # Both suffixes and the length call are covered by outcomes() below.
        if s in (' landed!', ' escaped.') or '{NUM}' in s:
            continue
        if '{B1}' in s:
            tests = [(a, row) for a in range(25) for row in (0, 1, 3)]
        elif '{' in s:
            tests = [(a, 0) for a in (0, 1, 8, 9, 10, 98, 99, 100, 109, 110, 255)]
        else:
            tests = [(0, 0)]
        for v, row in tests:
            w = Window(en, row)
            r = w.r
            r[0x6DA] = v % 25
            r[0xC5] = r[0x56] = r[0x54] = v
            r[0x51] = v % 10
            r[0x53] = v % 5 + 1
            r[0x7DB] = min(v, 110)
            sale = (1, 9, 10, 99, 100, 999, 1000, 9999, 10000, 12345, 99999)[v % 11]
            r[0xA7:0xAC] = digits(sale)
            expected = s.format(B1=ANIMALS[v % 25], B2=r[0x7DB], B3=w.m.rd(0xC9CC + v % 25),
                                V0=v, V1=v, V2=v, V3=sale, V5=r[0x7DB],
                                A0=r[0x51], B0=r[0x53], ZERO=0)
            got = w.message(en[p:p+n])
            assert got == tidy(expected), (item['id'], expected, got, w.rows)
            if '{B1}' in s:
                assert not w.waits, (s, got, w.waits)
            count += 1
    print(f'Dialogue checks: {count} renderings including digit widths and animal combinations')


def outcomes(en, names):
    count = 0
    for fish, name in enumerate(names):
        for code, suffix in ((0xD1, 'got away.'), (0xD2, 'landed!'), (0xD3, 'escaped.')):
            for row in (0, 1):
                w = Window(en, row)
                w.r[0x7E5] = fish // 12 + 1
                w.r[0x40] = fish % 12
                w.r[0x6D0] = code
                got = w.call(0x824D)
                if code == 0xD2 and fish not in BONUS and fish != 58:
                    assert got == name, (name, got)
                    got = w.call(0x82AD)
                    expected = f'{name} Landed! {w.r[0x6CD]} cm.'
                    assert len(w.rows) == 2 and (row or not w.waits)
                else:
                    expected = f'{name} {suffix}'
                    assert not w.waits, (name, code, w.waits)
                assert got == expected, (fish, got, expected)
                count += 1
    print(f'Catch message checks: {count} combinations of name, suffix and row')


def planar(rows):
    """PC Engine 4 bpp tile: foreground 15 over background 4."""
    return bytes(v for row in rows for v in (row, row)) + bytes(v for row in rows for v in (255, row))


def fonts(en):
    m, r = cpu(en, 34)
    writes = []
    m.on_vram_write = lambda a, v, pc: writes.append(a)
    run(m, 0x8403, {}, limit=50000)
    assert writes == list(range(0x7000, 0x7E00))
    menu = MenuFont(LABELS.values()).pixels
    assert m.vram[0xE000:0xFC00] == b''.join(planar(menu[i:i+8]) for i in range(0, len(menu), 8))

    font = FONT.read_bytes()
    chars = [c for c in range(32, 123) if c == 32 or
             m.rd(0xB732 + c-32) != m.rd(0xB732) or m.rd(0xB78D + c-32) != m.rd(0xB78D)]
    for left, right in zip(chars, reversed(chars)):
        r[0x3E] = 1  # omit the BAT update
        r[0x18:0x1C] = bytes((0, 0x22, left, right))
        writes.clear()
        run(m, 0xBB87, {})
        want = bytearray()
        for half in (0, 8):
            for c in (left, right):
                off = 16*(c-32) + half
                want.extend(planar(font[off:off+8]))
        assert writes == list(range(0x2200, 0x2240)) * 2
        assert m.vram[0x4400:0x4480] == want, (chr(left), chr(right))
    print(f'VRAM checks: 224 menu tiles and {len(chars)} dialogue characters on both halves')


def guide_cards(en, names):
    # Run the real page/index dispatcher for every card. Catch ID 41
    # (River Prawn) goes in the creel but does not have a card.
    slots = iter(i for i in range(58) if i not in BONUS and i != 41)
    cases = 0
    for page, size in enumerate((6, 5, 6, 5, 6, 5, 5, 5, 5, 4), 1):
        for entry in range(1, size+1):
            index = next(slots)
            for expected in (100+index, 0, 9, 10, 99, 100, 109, 255):
                m, r = cpu(en, 82)
                r[0xDA], r[0xDB] = page, entry
                r[0x780:0x7BB] = range(100, 159)
                r[0x780+index] = expected
                screen = {}

                def show():
                    dest = m.zp16(0x8B)
                    p = m.zp16(0x12)
                    while m.rd(p+1):
                        lo, hi = m.rd(p), m.rd(p+1)
                        if hi == 0xC6:       # count digit
                            text = str(r[0x5B]) + ' '
                        elif hi == 0x82:     # fixed length digit
                            assert 0x4F <= lo <= 0x58
                            text = chr(lo - 0x4F + 48) + ' '
                        else:
                            text = bytes((lo, hi)).decode('ascii')
                        for c in text:
                            assert 5 <= dest % 64 <= 26 and screen.get(dest, ' ') == ' ', (dest, page, entry)
                            screen[dest] = c
                            dest += 1
                        p += 2

                run(m, 0x96EE, {0xA039: show})

                def row(at):
                    return ''.join(screen.get(at+i, ' ') for i in range(5, 27)).strip()

                assert row(0x440) == names[index], (index, names[index], row(0x440))
                assert row(0x4C0).startswith('Length ') and row(0x4C0).endswith('cm')
                assert row(0x540).replace(' ', '') == 'Caught' + str(expected)
                assert row(0x5C0).startswith('Use ')
                cases += 1
    assert next(slots, None) is None
    print(f'Guide checks: {cases} card layouts, catch IDs and numeric fields')


def inventory(disc):
    # Populate the live menu buffer with the game's own row packer. A
    # correct-looking menu can still invoke the wrong action: the game
    # reads the tile at the cursor as an opcode. Test sparse inventories,
    # both food columns and the copied routines in the older program.
    actions = (0x846A, 0x85B1, 0x862A, 0x86AC, 0x8773, 0x87C9, 0x87FB)
    healing = (5, 20, 25, 40, 60)
    positions = (28, 76, 124, 172, 220, 38, 86, 134, 182, 230)
    items, foods = 0, 0
    for sector, pack_items, pack_food, consume, cursor in (
            (18, 0x9D16, 0x9BF3, 0x915E, 0x46), (26, 0x9BAD, 0x9A8A, 0x9145, 0x71E)):
        # Chest bits stay set on the Key after the rod/apple rewards.
        # The Tub also has three nonzero states. Check every combination.
        bit = (0, 1)
        masks = product(bit, (0, 1, 3, 5, 7), bit, (0, 1, 2, 3), bit, bit, bit)
        for mask, flags in enumerate(masks):
            m, r = cpu(disc, sector)
            r[0xF00:0x1040] = b'\x8f\x72' * 160
            owned = bytes(flags)
            # The unused older packer reads Axe/Apple three bytes
            # farther on and only resets the first five working flags.
            tail = 0x7D5 if sector == 18 else 0x7D8
            r[0x7D0:0x7D5] = owned[:5]
            r[tail:tail+2] = owned[5:]
            run(m, pack_items, {})
            assert r[0x7D0:0x7D5] == owned[:5]
            if sector == 18:
                assert r[tail:tail+2] == owned[5:]
            m.mem[0x82][:] = disc[10*2048:14*2048]
            r[0x2A] = 2
            seen = []
            want = [pc for pc, have in zip(actions, owned) if have]
            for row in range(7):
                assert (r[0xF18+40*row] != 0x8F) == (row < len(want))
                r[0x46] = row
                run(m, 0x83E7, {pc: lambda: seen.append(m.pc) for pc in actions})
                if row < len(want):
                    assert seen == want[:row+1], (sector, mask, row, want, seen)
                    items += 1
            assert seen == want

        # Stock uses quantity minus one, so $FF means absent. Test every
        # subset with single servings and pairs, ten of a kind, and a
        # mixed full lunch box with an odd break across the two columns.
        stocks = {bytes(q if mask & (1 << i) else 255 for i in range(5))
                  for mask in range(32) for q in (0, 1)}
        stocks.update(bytes(9 if i == j else 255 for i in range(5)) for j in range(5))
        stocks.add(bytes((0, 2, 1, 0, 2)))
        for mask, stock in enumerate(sorted(stocks)):
            m, r = cpu(disc, sector)
            r[0xF00:0x1040] = b'\x8f\x72' * 160
            r[0x7BB:0x7C0] = stock
            run(m, pack_food, {})
            m.mem[0x82][:] = disc[(sector+4)*2048:(sector+8)*2048]
            order = [i for i, qty in enumerate(stock) if qty != 255 for _ in range(qty+1)]
            for k, row in enumerate((0, 5, 1, 6, 2, 7, 3, 8, 4, 9)):
                assert (r[0xF00+positions[row]] != 0x8F) == (k < len(order))
                if k >= len(order):
                    continue
                food = order[k]
                for hp in (1, 109, 110):
                    r[0x7BB:0x7C0] = stock
                    r[0x7DB], r[0x7E6] = 110, hp
                    r[0x2A] = r[0x702] = 0x10
                    r[cursor] = row
                    run(m, consume, dict.fromkeys((0xA0E1, 0xA039, 0xA02A, 0xA03F, 0xA0FC)))
                    expected = bytearray(stock)
                    if hp < 110:
                        expected[food] = (expected[food]-1) & 255
                    assert r[0x7BB:0x7C0] == expected, (sector, mask, row, food)
                    assert r[0x7E6] == min(110, hp + healing[food])
                    foods += 1
    return items, foods


def questions(disc):
    """Restore the backdrop, then overlay the prompt at its original offset."""
    for site, pos in ((0x80DE, 0x91), (0x8398, 0x291)):
        m, r = cpu(disc, 18)
        r[0x7D:0x7F] = pos.to_bytes(2, 'little')
        # Distinct byte at every location so a shifted row cannot pass.
        m.vram[0xB200:0xB2D8] = bytes(range(216))
        writes = []
        m.on_vram_write = lambda a, v, pc: writes.append(a)
        assert m.rd(site) == 0x20  # JSR
        run(m, m.rd16(site+1), {0xA522: None})  # skip sprite transfer
        box = [pos + y*64 + x for y in range(9) for x in range(12)]
        prompt = [pos + y*64 + x for y in range(6) for x in range(2, 12)]
        assert writes == box + prompt
        assert (r[0x6D4], r[0x2D]) == (2, 0)
        for y in range(9):
            expected = bytearray(range(y*24, y*24+24))
            if y < 6:
                p = 0xDD35 + y*20
                expected[4:] = bytes(m.rd(p+i) for i in range(20))
            at = 2 * (pos + 64*y)
            assert m.vram[at:at+24] == expected
    print('Prompt checks: inn and fish buyer backgrounds, Yes/No tiles and selection')


def backup(disc):
    """Five title error paths must draw two distinct lines even with a stale area."""
    stubs = dict.fromkeys((0xE093, 0x8545, 0xA03F, 0x81DC, 0x81AC))
    stubs.update(Window(disc).stubs)
    del stubs[0xBB87]  # exercise the real glyph writer
    for pc in (0x80EF, 0x8104, 0x8135, 0x814A, 0x8177):
        for area in (0, 5):
            m, r = cpu(disc, 34)
            r[0x7E5], r[0x3A] = area, 87
            run(m, pc, stubs, limit=60000)
            assert r[0x7E5] == 0 and m.zp16(0x18) == 0x7580 and r[0x3A] == 22
            assert m.vram[0x64C:0x64C+44:4] == bytes(range(0, 44, 4))
            assert m.vram[0x7CC:0x7CC+44:4] == bytes(range(44, 88, 4))
    print('Backup checks: both lines of all five title errors with fresh and stale area IDs')


def title_controls(jp, en):
    """Enter at the real cursor call, including the sprite upload tail call."""
    count = 0

    def tick(m, r, step):
        r[0x75], r[0x77] = int(step < 0), int(step > 0)
        calls = []
        run(m, 0x81AC, {0xA03F: lambda: calls.append(r[0x888])})
        assert calls == [r[0x888]] and r[0x889] == r[0x88B] == 0
        return r[0x888]

    for phase, step in product(range(256), (-1, 1)):
        start = 0xB4 if step > 0 else 0xD4
        once, twice = start + 16*step, start + 32*step
        m, r = cpu(jp, 34)
        r[0x888], r[0x29] = start, phase
        assert tick(m, r, step) == (once if phase % 4 == 3 else start)
        m, r = cpu(en, 34)
        r[0x888], r[0x29] = start, phase
        assert tick(m, r, step) == once
        assert r[0x29] == 0 and r[0x88A] == (0 if (phase + 1) & 8 else 0x60)
        for _ in range(3):
            assert tick(m, r, step) == once
        assert tick(m, r, step) == twice
        assert tick(m, r, step) == twice  # no wrap at either end
        assert tick(m, r, -step) == once  # immediate reversal
        assert tick(m, r, 0) == once
        assert tick(m, r, -step) == start  # release and tap the same direction
        count += 1

    m, r = cpu(en, 34)
    r[0x888] = 0xB4
    for phase in range(1, 257):
        assert tick(m, r, 0) == 0xB4
        assert r[0x29] == phase % 256 and r[0x88A] == (0 if phase & 8 else 0x60)
    print(f'Title checks: {count} tap, hold, reverse and release cases, plus one idle cycle')


def verify(jp, en, names):
    title_controls(jp, en)
    backup(en)
    questions(en)
    items, foods = inventory(en)
    assert (items, foods) == inventory(jp)
    print(f'Inventory checks: {items} item commands and {foods} food, quantity and HP cases')
    levels(jp, en)
    catches(jp, en)
    messages(en)
    outcomes(en, names)
    fonts(en)
    guide_cards(en, names)
