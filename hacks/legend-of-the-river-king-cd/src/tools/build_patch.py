"""Build the English data track.  usage: build_patch.py track02.bin out_track02.bin
Patches are applied to both data copies (copy 2 = sector + 1478)."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from asm6280 import asm
from cdsector import mode1
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
from track import PREGAP, COPY2, RAW, check
import english_font as ef
MAIN_SECTOR = 58           # main program, loaded to $A000 (banks $86/$87)

class Track:
    def __init__(s, path):
        with open(path, 'rb') as f:
            s.raw = bytearray(f.read())
        check(s.raw)
        s.dirty = set()
    @staticmethod
    def chunks(sec, off, size):
        """Translate a payload span into raw offsets, skipping headers and parity."""
        pos = sec * 2048 + off
        if min(sec, off, size) < 0 or pos + size > COPY2 * 2048:
            raise ValueError(f'Outside first data copy: sector {sec}, offset {off}, size {size}')
        while size:
            sector, start = divmod(pos, 2048)
            take = min(size, 2048 - start)
            yield (PREGAP + sector) * RAW + 16 + start, take
            pos += take
            size -= take

    def read(s, sec, off=0, n=2048):
        return b''.join(s.raw[p:p+k] for p, k in s.chunks(sec, off, n))

    def write(s, sec, off, data, both=True):
        index = 0
        for p, k in s.chunks(sec, off, len(data)):
            for base in ((0, COPY2) if both else (0,)):
                dest = p + base * RAW
                s.raw[dest:dest+k] = data[index:index+k]
                s.dirty.add(dest // RAW)
            index += k

    def write_main(s, addr, data, expect=None):
        off = addr - 0xA000
        if expect is not None:
            cur = s.read(MAIN_SECTOR + off // 2048, off % 2048, len(expect))
            assert cur == expect, 'unexpected bytes at $%04X: %s' % (addr, cur.hex())
        s.write(MAIN_SECTOR, off, data)
    def save(s, path):
        for n in s.dirty: s.raw[n * RAW:(n + 1) * RAW] = mode1(s.raw[n * RAW:(n + 1) * RAW])
        open(path, 'wb').write(s.raw)

WRITER = '''
tiles:                    ; 16x16 1bpp glyph at $C12E -> 4 tiles at VRAM [$18]
    clx
t0: lda #$00
    sta $f7
    sta !$0000
    lda $18
    sta !$0002
    lda $19
    sta !$0003
    lda #$02
    sta $f7
    sta !$0000
    phx
    ldy #$08
t1: lda $c12e,x
    sta !$0002
    sta !$0003
    inx
    inx
    dey
    bne t1
    plx
    phx
    ldy #$08
t2: lda #$ff
    sta !$0002
    lda $c12e,x
    sta !$0003
    inx
    inx
    dey
    bne t2
    clc
    lda #$10
    adc $18
    sta $18
    bcc t3
    inc $19
t3: pla
    eor #$01
    tax
    and #$01
    bne t0
    txa
    clc
    adc #$10
    tax
    cpx #$20
    bne t0
    rts

'''

def insert_script(t):
    """Install dialogue in both data copies, respecting shared slot boundaries."""
    from encode import encode
    from tr_main import FIXED
    import text_slots as slots

    n = 0
    chars = set()
    slots.move_counters(t)
    for item, off, size, b in slots.dialogue(slots.manifest()):
        chars.update(v for v in b if 0 < v < 128)
        if item['off'] in slots.INTRO:
            ef.move_intro(t, item['off'] - 58 * 2048 + 0xA000, b)
        else:
            t.write(0, off, b.ljust(size, b'\0'))
        n += 1
    for off, (size, en) in FIXED.items():
        b = encode(en, reflow=False); assert len(b) <= size, (hex(off), en)
        chars.update(b[:-2])
        t.write(0, off, b.ljust(size, b'\0'))
        n += 1
    from tr_main import ANIMALS
    offs = bytearray(); names = bytearray()
    for a in ANIMALS:
        assert 0 < len(a.encode('ascii')) <= 24, a
        offs.append(len(names)); s = (' ' + a) if len(a) % 2 else a
        # Both readers ($C656 and the older $C59E) test only the first
        # byte of the next pair. The byte offset table allows odd starts.
        names += s.encode('ascii') + b'\0'
    assert len(ANIMALS) == 25 and len(names) <= slots.ANIMAL_SIZE, len(names)
    for pointer in slots.ANIMAL_TABLES:
        t.write(0, pointer, bytes(offs) + bytes(names).ljust(slots.ANIMAL_SIZE, b'\0'))
    chars.update(v for v in names if v)
    return n, chars

MENU_SECTORS = (9, 19, 20, 21, 27, 28, 29, 65, 66)
def is_blank(w): return (w & 0xFFF) in (0x28F, 0x272)
def insert_menus(t):
    """Rewrite window templates: kanji glyph cells -> two stacked 8x8 tiles per column."""
    from templates import find_labels
    from tr_menus import LABELS
    from menu_font import MenuFont, item_commands
    font = MenuFont(LABELS.values())
    data = bytearray()
    for n in range(1478): data += t.read(n)
    done = 0
    for p, b, n, jp in find_labels(bytes(data), 0, 1478 * 2048):
        if p // 2048 not in MENU_SECTORS: continue
        en = LABELS[jp]
        room = n
        while True:
            q1, q2 = p + 2 * room, b + 2 * room
            wt = data[q1] | data[q1 + 1] << 8; wb = data[q2] | data[q2 + 1] << 8
            if is_blank(wt) and is_blank(wb) and room < n + 4: room += 1
            else: break
        tiles = font.tiles(en)
        assert len(tiles) <= room, (jp, en, room)
        tiles += font.tiles(' ') * (n - len(tiles))
        for k, index in enumerate(tiles):
            for base, half in ((p, 0), (b, 1)):
                o = base + 2 * k; w = data[o] | data[o + 1] << 8
                pal = w & 0xF000
                tile = 0x700 + index[half]
                nw = pal | tile
                data[o] = nw & 255; data[o + 1] = nw >> 8
                t.write(0, o, bytes([nw & 255, nw >> 8]))
        done += 1
    ef.install_menu(t, font.pixels)
    item_commands(t)
    return done


# The old blink code wrote $00 to $288b on every poll, even though the
# title already does this at $8f1d. Keep the original neutral timing by
# using those cycles and a tail call to the sprite upload for the new
# direction check. The hook and latch live after both handlers
# in unused title overlay RAM. A reload resets the latch.
TITLE_PAD = """
    inc $29
    lda $29
    and #8
    bne dark
    lda #$60
    sta $288a
    jmp pad
dark:
    lda #0
    sta $288a
pad:
    lda $75
    asl
    ora $77
    bne $8f80
    sta $8f90
"""
TITLE_PRESS = """
    cmp $8f90
    sta $8f90
    beq $8f43
    bra $8f49
"""


def title_controls(t):
    code = asm(TITLE_PAD, 0x8F24)
    press = asm(TITLE_PRESS, 0x8F80)
    assert len(press) <= 0x10
    assert t.read(35, 0x71B, 5) == bytes.fromhex('a9008d8b28')
    assert t.read(35, 0x724, len(code)) == bytes.fromhex(
        'e629a5292908d00da9608d8a28a9008d8b284c438fa9008d8a28a9008d8b28')
    assert len(code) == 0x8F43 - 0x8F24
    assert t.read(34, 0x1AF, 4) == bytes.fromhex('203fa060')
    assert t.read(35, 0x780, 0x11) == bytes(0x11)
    t.write(34, 0x1AF, asm("jmp $a03f", 0x81AF))
    t.write(35, 0x724, code)
    t.write(35, 0x780, press)


def build(src, dst):
    t = Track(src)
    title_controls(t)
    n, chars = insert_script(t)
    print('menu labels', insert_menus(t))
    import signs
    print('sign tiles', signs.patch(t, b''.join(t.read(n) for n in range(1478))))
    import catch_names
    print('catch names', catch_names.rebuild(t))
    import fish_guide
    print('fish guide pool', fish_guide.rebuild(t, chars))
    for name in catch_names.EXTRA.values():
        chars.update(name.encode('ascii'))
    ef.install(t, WRITER, chars)
    import logo
    print('logo sprites', logo.patch(t))
    import title_sprites
    for off, data, exp in title_sprites.patches():
        sec, o = divmod(off, 2048)
        if exp is not None: assert t.read(sec, o, len(exp)) == exp, hex(off)
        t.write(sec, o, data)
    import progression
    progression.apply(t)
    t.save(dst)
    print('inserted', n, 'strings')

if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2])
