#!/usr/bin/env python3
"""Build the English ROM for Nushi Tsuri 64 (Rev 1).

  python3 tools/build.py            -> build/nushi64_en.z64 (+ build/report.txt)
  python3 tools/build.py --bps      -> also build/nushi64_en.bps

Each translated string is written in place as tokens: text parts become "EC hi lo" (an id into
the English bank at ROM 0xF00000), template codes ({num}=03, {s4}=04, {s5}=05, {s7}=07,
{s8}=08, {sA}=0A) stay as bytes so the game's own formatter fills them in, then 00.
{name} stays inside the English text (0x06) and the renderer reads the player's name itself.
The renderer (engine/textengine.c) is built with mips-linux-gnu-gcc and placed over the kanji font.
"""
import json, glob, os, re, struct, subprocess, sys

GAME = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(GAME, 'toolkit'))
from rhtk import n64 as rn64, patch as rpatch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import icons

ROM_IN = os.path.join(GAME, 'rom', 'original.z64')
OUT = os.path.join(GAME, 'build')
SRC = os.path.join(GAME, 'engine')
EN_ROM = 0xF00000
EN_END = 0x1000000
ENGINE_ROM = 0xA2598          # RAM 0x800A1998, the kanji font
ENGINE_MAX = 0xA400
RAM_DELTA = 0x7FFFF400        # boot segment RAM - ROM
HOOKS = {0x8003E838: 'en_entry_msg', 0x8003E508: 'en_entry_label'}

PH = {'{num}': 3, '{s4}': 4, '{s5}': 5, '{s7}': 7, '{s8}': 8, '{sA}': 10}
JPPH = {'[03]': 3, '[04]': 4, '[05]': 5, '[07]': 7, '[08]': 8, '[0A]': 10}
CHARMAP = {'’': "'", '‘': "'", '“': '"', '”': '"', '…': '...',
           '—': '--', '–': '-', 'é': 'e', '×': 'x', '　': ' '}


def enc_text(s):
    """English text part -> bank bytes."""
    s = s.replace('{name}', '\x06').replace('{page}', '\x0c').replace('\n', '\x01')
    # {pre} (first) + {X}: template that takes back the text before it on the line (emit_en in the engine)
    s = s.replace('{pre}', '\x10').replace('{X}', '\x11')
    # packed-table layout segments {@start,count}: 0x0E, start + 0x20, count + 0x20 (see layout() in the engine)
    s = re.sub(r'\{@(\d+),(\d+)\}', lambda m: '\x0e' + chr(0x20 + int(m.group(1))) + chr(0x20 + int(m.group(2))), s)
    for k, v in icons.CODES.items():      # season symbols: extra glyphs 0x80.. (tools/icons.py)
        s = s.replace(k, chr(v))
    out = bytearray()
    for ch in s:
        ch = CHARMAP.get(ch, ch)
        for c in ch:
            o = ord(c)
            if o in (1, 6, 12, 14, 16, 17) or 0x20 <= o <= 0x7e or o in icons.CODES.values():
                out.append(o)
            else:
                raise ValueError('unsupported character %r' % c)
    return bytes(out)


def split_parts(en):
    parts = []
    for tok in re.split(r'(\{num\}|\{s4\}|\{s5\}|\{s7\}|\{s8\}|\{sA\})', en):
        if tok in PH:
            parts.append(PH[tok])
        elif tok and set(tok) == {'\n'}:
            parts.extend([1] * len(tok))
        elif tok:
            parts.append(tok)
    return parts


# char select header: one table for the place (4 cells each, in jump-table order, Stream first)
# and one for season + time (2 cells each); see charsel_patches()
CS_PLACES = ['Stream', 'Coast', 'Breakwater', 'Plains', 'Marsh', 'Pond', 'Midstream', 'Lake', 'Creek',
             'Alpine Lake', 'Home']
EXTRA_STRINGS = [
    ('cs_loc', ''.join('{@%d,4}%s' % (4 * k, t) for k, t in enumerate(CS_PLACES))),
    ('cs_st', '{@0,2}Spr{@2,2}Sum{@4,2}Fall{@6,2}Win{@8,2}Mrn   {@10,2}Day  {@12,2}Eve  {@14,2}Ngt  '),  # times padded: ink stays left of the box edge
]
XS_ROM = ENGINE_ROM + ENGINE_MAX - 16      # 2 x 8 bytes of token strings at the end of the font area


def charsel_patches(rom, XSTR):
    """Character select (name-entry overlay ROM 0x960510 at RAM 0x801E1DF0).  The info box header
    (place, season, time) cut single kanji cells out of the kanji palette 0x800B377C, the girls'
    name grid 0x800B3930 and the 0x800B446C table; English words need 2-4 cells, so the header now
    draws from two new layout tables, and the family label gets 2 cells."""
    OVL = 0x7F8818E0
    def word(ram, old, new):
        o = ram - OVL
        assert struct.unpack('>I', rom[o:o + 4])[0] == old, '%08X: %08X' % (ram, struct.unpack('>I', rom[o:o + 4])[0])
        rom[o:o + 4] = struct.pack('>I', new)
    def imm(ram, old, new):              # addiu v0,zero,old -> new
        word(ram, 0x24020000 | old, 0x24020000 | new)
    NOP = 0
    loc_ram, st_ram = XS_ROM + RAM_DELTA, XS_ROM + 8 + RAM_DELTA
    rom[XS_ROM:XS_ROM + 8] = XSTR['cs_loc'] + bytes(8 - len(XSTR['cs_loc']))
    rom[XS_ROM + 8:XS_ROM + 16] = XSTR['cs_st'] + bytes(8 - len(XSTR['cs_st']))
    def ptr(ram_lui, old_lo, new):       # lui a0,0x800B ; addiu a0,a0,old_lo -> new address
        hi = (new + 0x8000) >> 16; lo = new & 0xFFFF
        word(ram_lui, 0x3C04800B, 0x3C040000 | hi)
        word(ram_lui + 4, 0x24840000 | old_lo, 0x24840000 | lo)
    # place: both renders of the kanji palette -> cs_loc; every case x=8, its own 4 cells, extra quads off
    ptr(0x801E5A54, 0x377C, loc_ram)
    ptr(0x801E5C28, 0x377C, loc_ram)
    imm(0x801E5A74, 0x18, 8); imm(0x801E5A9C, 0x12, 40); imm(0x801E5AA8, 1, 4)        # home
    cases = [(0x801E5CA8, 0x18, 13, 2), (0x801E5CE4, 0x10, 15, 3), (0x801E5D20, 0x18, 4, 2),
             (0x801E5D5C, 0x18, 9, 1), (0x801E5D98, 0x18, 8, 1), (0x801E5DD4, 0x18, 3, 1),
             (0x801E5E40, 0x18, 7, 1), (0x801E5E7C, 0x18, 1, 1), (0x801E5EE8, 0x10, 6, 1)]
    for k, (a, x, st, n) in enumerate(cases):    # cases 0..8 -> entries 1..9
        imm(a, x, 8); imm(a + 0xC, st, 4 * (k + 1)); imm(a + 0x18, n, 4)
    imm(0x801E5F84, 0x18, 8); imm(0x801E5F98, 1, 4)                                  # case 9 (Stream) uses cell 0
    for a in (0x801E5E30, 0x801E5ED8, 0x801E5F44, 0x801E5F74, 0x801E5FDC):            # 2nd/3rd kanji quads
        word(a, 0x0C01B5E0, NOP)
    # season: girls' grid cells 10/22/34/46 -> cs_st 0/2/4/6, 2 cells at x 0x48
    ptr(0x801E6290, 0x3930, st_ram)
    for a, old, new in ((0x801E6330, 0x0A, 0), (0x801E6344, 0x16, 2), (0x801E6358, 0x22, 4), (0x801E636C, 0x2E, 6)):
        imm(a, old, new)
    imm(0x801E63A8, 1, 2)
    # time: 0x800B446C cells 5-8 -> cs_st 8/10/12/14, 2 cells at x 0x68
    ptr(0x801E63D0, 0x446C, st_ram)
    for a, old, new in ((0x801E6470, 5, 8), (0x801E6484, 6, 10), (0x801E6498, 7, 12), (0x801E64AC, 8, 14)):
        imm(a, old, new)
    imm(0x801E64C0, 0x60, 0x68); imm(0x801E64E8, 1, 2)
    # family label: cells 0-5 of the 0x800B3710 table -> 2-cell words at cells 16..26 (system_0305)
    word(0x801E6598, NOP, 0x24020010)                     # jr delay slot: v0 = 16 for the case that stores $zero
    word(0x801E65A0, 0xA020F43A, 0xA022F43A)              # sb zero -> sb v0
    for a, old in ((0x801E65AC, 1), (0x801E65C0, 2), (0x801E65D4, 3), (0x801E65E8, 4), (0x801E65FC, 5)):
        imm(a, old, 16 + 2 * old)
    imm(0x801E6610, 1, 2)
    # save panel, name line (0x801E521C): the quad had one cell per character, so a 7-letter name
    # ran 24 px past the 128 px panel and wrapped onto the family label.  Seven letters are at most
    # 63 px, and label_cells() always defines 4 cells, so draw exactly 4.
    word(0x801E55A0, 0x93C20015, 0x24020004)              # lbu v0,0x15(fp) -> addiu v0,zero,4
    word(0x801E6640, 0x24040028, 0x2404002C)              # name x 40 -> 44: a gap after "Lil Bro"
    # name grid lookup (0x801E8E50): the game reads rows 0-4 with a 13-byte stride (10 kana + a 2-byte
    # kanji + newline) and rows 5-10 as 2-byte kanji; the Latin grid has 11 one-byte letters per row
    word(0x801E8E6C, 0x28640037, 0x28640079)              # slti a0,v1,55 -> 121: every row takes the 1-byte path
    word(0x801E8EB8, 0x00641821, NOP)                     # row*13 -> row*12
    # dakuten / handakuten buttons compare against grid bytes at fixed offsets: point them at a newline
    o = 0x801FC580 - OVL
    assert rom[o:o + 25] == bytes.fromhex('010203050e0f10121b1c1d1f28292a2c3536373905121f2c39')
    rom[o:o + 25] = bytes([11] * 25)
    # ...and their key caps (two 16x16 4bpp sprites at RAM 0x8009E490 / 0x8009E510, 1 = clear, 0 = ink)
    # are wiped: the voicing marks mean nothing on a Latin keyboard and the keys no longer do anything.
    for spr, row5 in ((0x9F090, '111111001111111'), (0x9F110, '111111100011111')):
        assert rom[spr:spr + 40] == b'\x11' * 40 and rom[spr + 40:spr + 48] != b'\x11' * 8, hex(spr)
        rom[spr:spr + 0x80] = b'\x11' * 0x80



def text_px(t):
    """pixel width of an ASCII string in the engine font (engine/font.h)"""
    global _FONTW
    try:
        _FONTW
    except NameError:
        m = re.search(r'FONTW\[95\]=\{([^}]*)\}', open(os.path.join(SRC, 'font.h')).read())
        _FONTW = [int(x) for x in m.group(1).split(',')]
    return sum(_FONTW[ord(c) - 0x20] for c in t)


BOARD_TITLES = ['system_0370', 'system_0371', 'system_0372', 'system_0373', 'system_0374', 'system_0375']
BOARD_SUFFIX_X = 0x44


def board_patches(rom, allents):
    """Tournament record board (name-entry overlay, routine 0x801FB200).
    - Rank: the game drew a digit cell and then cell 1 of the header table (the kanji 'rank'), which
      in English is the right half of "Rank".  The header table now carries st/nd/rd/th in cells
      6-9 and the second draw picks one by rank.
    - Unit: one cell out of g / cm / fish / kinds becomes a 2-cell word (cells idx*2, idx*2+1).
    - Title: per-board x and cell count from the English widths (centred on x 0x90)."""
    OVL = 0x7F8818E0
    def block(ram, first, words, n):
        o = ram - OVL
        assert struct.unpack('>I', rom[o:o + 4])[0] == first, '%08X: %s' % (ram, rom[o:o + 4].hex())
        assert len(words) <= n
        words = list(words) + [0] * (n - len(words))
        rom[o:o + 4 * n] = struct.pack('>%dI' % n, *words)
    JAL_DRAW = 0x0C01B5E0                 # jal 0x8006D780
    block(0x801FB52C, 0x24020048, [
        0x3C018022,                        # lui   at,0x8022
        0x24020000 | BOARD_SUFFIX_X,       # addiu v0,zero,x
        0xA422CE24,                        # sh    v0,-0x31dc(at)
        0x3C028024, 0x244249F0,            # v0 = 0x802449F0 (header table texture)
        0xAC22CE18,                        # sw    v0,-0x31e8(at)
        0x24020002, 0xA022F438,            # cmd 2: one cell
        0xA020F439,
        0x93C20038,                        # lbu   v0,0x38(fp)   rank 0..5
        0x2C430003,                        # sltiu v1,v0,3
        0x14600002, 0,                     # bnez  v1,+2
        0x24020003,                        # addiu v0,zero,3
        0x24420006,                        # addiu v0,v0,6       cells 6 st, 7 nd, 8 rd, 9 th
        0xA022F43A,
        0x2402FFFF, 0xA022F43B,
        0x2424CE18,                        # addiu a0,at,-0x31e8
        JAL_DRAW, 0], 22)
    block(0x801FBB2C, 0x240200D0, [
        0x3C018022,
        0x240200D0, 0xA422CE24,            # x = 0xD0
        0x3C028024, 0x244259F0,            # v0 = 0x802459F0 (unit table texture)
        0xAC22CE18,
        0xA020F438, 0xA020F439,            # cmd 0: run of cells
        0x93C2003B,                        # lbu   v0,0x3b(fp)   unit index
        0x00021040,                        # sll   v0,v0,1
        0xA022F43A,
        0x24020002, 0xA022F43B,            # 2 cells
        0x2402FFFF, 0xA022F43C,
        0x2424CE18,
        JAL_DRAW, 0], 22)
    byid = {e['id']: e for e in allents}
    xs, ns = [], []
    for k in BOARD_TITLES:
        w = text_px(byid[k]['en'])
        n = (w + 15) >> 4
        assert n == byid[k].get('cells'), '%s: set "cells": %d' % (k, n)
        assert w <= 200, k
        xs.append(0x90 - 0x30 - w // 2); ns.append(n)
    o = 0x801FC728 - OVL
    assert rom[o:o + 6] == bytes.fromhex('283020102030') and rom[o + 8:o + 14] == bytes.fromhex('0706080a0806')
    rom[o:o + 6] = bytes(xs)
    rom[o + 8:o + 14] = bytes(ns)


def input_patch(rom, sym, delta):
    """Boot input consumer 0x8000381C: snapshot-and-clear the button words at its start (engine
    in_snap) instead of reading them throughout and clearing at the end, which lost presses that
    a controller read OR'd in meanwhile (A on the name-entry OK was ignored in the emulator)."""
    def rd(ram): return struct.unpack('>I', rom[ram - delta:ram - delta + 4])[0]
    def wr(ram, w): rom[ram - delta:ram - delta + 4] = struct.pack('>I', w)
    assert rd(0x80003850) == 0x3C028016 and rd(0x80003854) == 0x8C426C00
    wr(0x80003850, 0x08000000 | ((sym['in_snap'] >> 2) & 0x3FFFFFF)); wr(0x80003854, 0)
    n = 0
    for ram in range(0x80003A80, 0x80004040, 4):
        w = rd(ram)
        if w == 0x9442C2E2 or w == 0x9442407A:            # lhu v0,-0x3D1E(v0) / lhu v0,0x407A(v0)
            tgt = sym['g_in'] + (2 if w == 0x9442C2E2 else 0)
            assert rd(ram - 4) == (0x3C028017 if w == 0x9442C2E2 else 0x3C028016), hex(ram)
            hi = (tgt + 0x8000) >> 16; lo = tgt & 0xFFFF
            wr(ram - 4, 0x3C020000 | hi); wr(ram, 0x94420000 | lo); n += 1
    assert n == 28, n
    for ram, w in ((0x8000404C, 0xA420407A), (0x80004054, 0xA420C2E2), (0x8000405C, 0xA420368C)):
        assert rd(ram) == w, hex(ram)
        wr(ram, 0)


def build_engine():
    subprocess.run(['sh', os.path.join(SRC, 'build_engine.sh')], check=True)
    binp = open(os.path.join(SRC, 'engine.bin'), 'rb').read()
    sym = {}
    for line in open(os.path.join(SRC, 'engine.sym')):
        a, t, n = line.split()
        sym[n] = int(a, 16)
    return binp, sym


def main():
    want_bps = '--bps' in sys.argv
    rom = bytearray(open(ROM_IN, 'rb').read())
    os.makedirs(OUT, exist_ok=True)
    report = []

    allents = []
    for f in sorted(glob.glob(os.path.join(GAME, 'script', '*.json'))):
        allents += json.load(open(f))['entries']
    allents.sort(key=lambda e: int(e['offset'], 16))
    # stable ids: the first text part of entry k is id k; extra parts of templates get ids from 6000
    for k, e in enumerate(allents):
        e['_id'] = k
    entries = [e for e in allents if not e['notes'].startswith('SKIP')]
    fill = '--fill' in sys.argv
    if fill:
        lo, hi = [int(x, 16) for x in os.environ.get('FILL_RANGE', '0-1000000').split('-')]
        for e in entries:
            if not e.get('en') and lo <= int(e['offset'], 16) < hi:
                ph = re.findall(r'\[0[34578A]\]', e['jp'])
                inv = {v: k for k, v in PH.items()}
                e['en'] = '#%s' % e['id'].split('_')[-1] + ''.join(' ' + inv[JPPH[m]] for m in ph)
    starts = sorted(int(e['offset'], 16) for e in entries)

    NIDS = 112 * 112
    bank = [None] * NIDS       # id -> bytes
    bank_cells = [0] * NIDS    # glyph count of the Japanese (labels define that many cells)
    extra = 6000
    short = {}          # text -> short id (0x1C nn tokens, ids 5900..6027)
    written_end = 0
    raw = open(ROM_IN, 'rb').read()
    placed = 0
    errors = 0
    for e in entries:
        en = e.get('en', '')
        if not en:
            continue
        off = int(e['offset'], 16)
        jp_ph = [JPPH[m] for m in re.findall(r'\[0[34578A]\]', e['jp'])]
        cont = en.endswith('{cont}')
        if cont:
            en = en[:-6]
        parts = split_parts(en)
        ph = [p for p in parts if isinstance(p, int) and p != 1]
        if ph != jp_ph:
            report.append('%s: placeholders %s, Japanese has %s' % (e['id'], ph, jp_ph))
            errors += 1
            continue
        o, end, cells = off, off + e['length'] - 1, 0
        while o < end:
            c = raw[o]
            o += 2 if 0xF0 <= c <= 0xF5 else 1
            if c >= 0x20 or c in (1,):
                cells += 1
        cells = e.get('cells', cells)       # a label that may be wider than the Japanese was
        if off < written_end:
            report.append('%s: starts inside the previous string, skipped' % e['id'])
            continue

        def encode(use_short):
            nonlocal_extra = []
            blob = bytearray()
            plan = []
            for k, p in enumerate(parts):
                if isinstance(p, int):
                    blob.append(p)
                    continue
                b = enc_text(p)
                if k == next(j for j, q in enumerate(parts) if not isinstance(q, int)):
                    blob += bytes([0xEC, 0x80 + e['_id'] // 112, 0x80 + e['_id'] % 112])
                    plan.append(('id', e['_id'], b))
                elif use_short and len(b) <= 24:
                    plan.append(('short', b, len(blob)))
                    blob += b'\x1c\x00'
                else:
                    plan.append(('extra', b, len(blob)))
                    blob += b'\xec\x00\x00'
            if use_short:
                # the first text part may also go short when the slot is tiny
                pass
            if not cont:
                blob.append(0)
            return blob, plan

        try:
            blob, plan = encode(False)
            if len(blob) > e['length']:
                blob, plan = encode(True)
            if len(blob) > e['length']:
                # last resort: the first part short as well
                fp = next((j for j, q in enumerate(parts) if not isinstance(q, int)), None)
                blob = bytearray(); plan = []
                for k, p in enumerate(parts):
                    if isinstance(p, int):
                        blob.append(p); continue
                    b = enc_text(p)
                    if len(b) <= 24:
                        plan.append(('short', b, len(blob))); blob += b'\x1c\x00'
                    else:
                        plan.append(('extra', b, len(blob))); blob += b'\xec\x00\x00'
                blob.append(0)
        except ValueError as x:
            report.append('%s: %s' % (e['id'], x))
            errors += 1
            continue
        if cont:
            nx = min(s_ for s_ in starts if s_ > off)
            if off + len(blob) > nx:
                report.append('%s: no room before the next string' % e['id'])
                errors += 1
                continue
            blob += b'\x1f' * (nx - off - len(blob))
        if len(blob) > e['length']:
            report.append('%s: needs %d bytes, slot has %d' % (e['id'], len(blob), e['length']))
            errors += 1
            continue
        nxt = [s_ for s_ in starts if off < s_ < off + len(blob) - (1 if cont else 0) and not cont]
        if nxt:
            report.append('%s: tokens would overwrite the string at 0x%X' % (e['id'], nxt[0]))
            errors += 1
            continue
        first = True
        for item in plan:
            if item[0] == 'id':
                bank[item[1]] = item[2]
                bank_cells[item[1]] = min(255, cells)
                first = False
            elif item[0] == 'short':
                b, at = item[1], item[2]
                if b not in short:
                    short[b] = len(short)
                    assert len(short) <= 100, 'too many short texts'
                    bank[5900 + short[b]] = b
                sid = short[b]
                blob[at + 1] = 0x80 + sid
                if first:
                    bank_cells[5900 + sid] = max(bank_cells[5900 + sid], min(255, cells)); first = False
            else:
                b, at = item[1], item[2]
                i = extra; extra += 1
                bank[i] = b
                blob[at + 1] = 0x80 + i // 112; blob[at + 2] = 0x80 + i % 112
                if first:
                    bank_cells[i] = min(255, cells); first = False
        written_end = off + len(blob)
        rom[off:off + len(blob)] = blob
        placed += 1
    if want_bps and (errors or placed != len(entries) or fill):
        missing = [e['id'] for e in entries if not e.get('en')]
        raise ValueError(f"Refusing BPS build: {placed}/{len(entries)} placed, "
                         f"{errors} errors, fill={fill}, missing={missing}, details={report}")

    # strings only reached through code patches (no slot of their own): token strings go in RAM
    XSTR = {}
    for name, en in EXTRA_STRINGS:
        i = extra; extra += 1
        bank[i] = enc_text(en)
        XSTR[name] = bytes([0xEC, 0x80 + i // 112, 0x80 + i % 112, 0])
    assert extra < NIDS and len(allents) < 6000
    last = max(i for i in range(NIDS) if bank[i] is not None) if any(b is not None for b in bank) else 0
    bank = [b if b is not None else b'' for b in bank[:last + 1]]
    bank_cells = bank_cells[:last + 1]

    # English bank
    hdr = bytearray(b'ENG1' + struct.pack('>I', len(bank)))
    table = bytearray()
    data = bytearray()
    base = 8 + 8 * len(bank)
    base = (base + 15) & ~15
    for b, cells in zip(bank, bank_cells):
        while len(data) % 8:
            data.append(0)
        table += struct.pack('>II', base + len(data), (cells << 24) | len(b))
        data += b
    blob = hdr + table
    blob += bytes(base - len(blob)) + data
    assert EN_ROM + len(blob) <= EN_END, 'English bank too big'
    assert set(rom[0xED7770:EN_ROM + len(blob)]) == {0xFF}, "free ROM is not 0xFF"
    rom[EN_ROM:EN_ROM + len(blob)] = blob

    # name entry: Latin letters on hiragana codes (see engine/mknative.py), English default names
    def latin(t):
        out = bytearray()
        for ch in t:
            if 'A' <= ch <= 'Z': out.append(0x30 + ord(ch) - 65)
            elif 'a' <= ch <= 'z': out.append(0x4A + ord(ch) - 97)
            elif ch.isdigit(): out.append(0x20 + int(ch))
            else: out.append({' ': 0x2B, '.': 0x2A, "'": 0x64, '-': 0x65, '&': 0x66, '!': 0xCA, '?': 0xCB}[ch])
        return bytes(out)
    rows = ['ABCDEFGHIJK', 'LMNOPQRSTUV', "WXYZ .-'!?&", 'abcdefghijk', 'lmnopqrstuv',
            'wxyz 012345', '6789       ', ' ' * 11, ' ' * 11, ' ' * 11, ' ' * 11]
    grid = b'\x01'.join(latin(r) for r in rows)
    for GRID in (0xB445C, 0xB4530):      # boys' and girls' grids, 202 bytes each (11 rows of 11)
        assert len(grid) < 202
        rom[GRID:GRID + 202] = grid + bytes(202 - len(grid))
    # "＜決定" buttons -> "<" and "OK" centred over the two cells (codes 0x67 / 0x68, see mknative.py)
    rom[0xB4528:0xB4528 + 5] = bytes([0xE5, 0x67, 0x68, 0, 0])
    NAMES = 0xB433C
    for k, nm in enumerate(['Hideo', 'Toshiko', 'Mariko', 'Ichiro', 'Jiro', 'Kyoko']):
        b = latin(nm)
        assert len(b) <= 7
        rom[NAMES + 8 * k:NAMES + 8 * k + 8] = b + bytes(8 - len(b))

    # name entry overlay (ROM 0x960510 at RAM 0x801E1DF0): Latin names are longer than the kanji defaults
    OVL = 0x7F8818E0
    def patch16(ram, old, new):
        o = ram - OVL
        w = struct.unpack('>I', rom[o:o + 4])[0]
        assert w & 0xFFFF == old, hex(ram)
        rom[o + 2:o + 4] = struct.pack('>H', new)
    patch16(0x801EA304, 4, 7)            # max name length: 4 kanji -> 7 letters (8-byte buffer)
    for ram, n in ((0x801EA42C, 4), (0x801EA44C, 6), (0x801EA46C, 5), (0x801EA48C, 6), (0x801EA4AC, 5), (0x801EA4CC, 7)):
        patch16(ram, rom[ram - OVL + 3], n)  # default names' character counts (Jiro, Ichiro, Kyoko, Mariko, Hideo, Toshiko)
    patch16(0x801E9FC8, 0x4211, 0x9CE7)  # name entry: placeholder (default) name grey 8/31 -> 19/31; thin Latin letters were hard to read
    patch16(0x801E52A8, 2, 3)            # family select: default-name label width 2 -> 3 cells (proportional letters)
    patch16(0x801E8850, 2, 3)
    charsel_patches(rom, XSTR)
    board_patches(rom, allents)

    # engine + hooks
    # HUD tiles (menus, status panel): English redraw; the location table goes into the engine
    import hud
    hud_tiles, hud_loc_tab, hud_edits = hud.build(bytes(rom))
    with open(os.path.join(SRC, 'hudloc.h'), 'w') as f:
        f.write('/* generated by tools/hud.py: {texel offset, x, width} per location id */\n')
        f.write('static const unsigned short HUD_LOC[10][3] = {%s};\n'
                % ', '.join('{%d, %d, %d}' % e for e in hud_loc_tab))
    # note screens (fishing / animal-plant / bug): place names drawn by the engine
    import notes, maplabel, newsmast
    notes.write_header(allents, os.path.join(SRC, 'hudnote.h'))
    maplabel.write_header()
    # title screen "Start" button and copyright line
    import title
    title.write_header(os.path.join(SRC, 'titletex.h'))
    newsmast.write_header(os.path.join(SRC, 'newsmast.h'))
    icons.write_header(os.path.join(SRC, 'icons.h'))
    binp, sym = build_engine()
    # name-entry box: x from the engine's g_namex instead of the 4-entry centring table, quad always 4 cells
    nx = sym['g_namex']
    o = 0x801E8A8C - OVL
    assert rom[o:o + 4] == bytes.fromhex('3c028024'), rom[o:o + 4].hex()
    hi = (nx + 0x8000) >> 16; lo = nx & 0xFFFF
    rom[o:o + 20] = struct.pack('>5I', 0x3C030000 | hi, 0x90630000 | lo, 0, 0, 0)  # lui v1,hi; lbu v1,lo(v1)
    o = 0x801E8B1C - OVL
    assert rom[o:o + 4] == bytes.fromhex('906393a0'), rom[o:o + 4].hex()
    rom[o:o + 4] = struct.pack('>I', 0x24030004)                                     # addiu v1,zero,4
    assert len(binp) <= ENGINE_MAX, 'engine too big: %d' % len(binp)
    rom[ENGINE_ROM:ENGINE_ROM + len(binp)] = binp
    # HUD tile data after the engine; headers {u16 len, u16 0, u32 src}
    pos = (ENGINE_ROM + len(binp) + 7) & ~7
    orig_tiles, heads = hud.load_tiles(bytes(rom))
    for i, t in enumerate(hud_tiles):
        if t == hud.pack(orig_tiles[i]):
            continue
        c = hud.lzenc(t)
        assert pos + len(c) <= XS_ROM, 'HUD data overflows the font area'
        rom[pos:pos + len(c)] = c
        h = heads[i]
        rom[h:h + 2] = struct.pack('>H', len(c))
        rom[h + 4:h + 8] = struct.pack('>I', pos + RAM_DELTA)
        pos = (pos + len(c) + 3) & ~3
    report.append('hud: data ends at RAM 0x%08X (font area ends 0x%08X)'
                  % (pos + RAM_DELTA, ENGINE_ROM + ENGINE_MAX + RAM_DELTA))
    for ram, field, val in hud_edits:
        o = ram - RAM_DELTA + hud.ITEM[field]
        rom[o:o + 2] = struct.pack('>H', val)
    notes.patch(rom, sym)
    maplabel.patch(rom, sym)
    title.patch(rom, sym)
    newsmast.patch(rom, sym)
    newsmast.patch_head(rom, sym)
    import pages
    print('pages:', pages.patch(rom))
    import shopart, fieldart, logo
    print('logo:', logo.patch(rom, sym), 'pieces + ladybug')
    print('shopart:', shopart.patch(rom))
    print('fieldart:', fieldart.patch(rom), 'outdoor plaques and banners')
    input_patch(rom, sym, RAM_DELTA)
    # location switch -> hud_loc(id, fp); then continue at 0x800095F0
    o = 0x800094D0 - RAM_DELTA
    assert rom[o:o + 4] == bytes.fromhex('00021880'), rom[o:o + 4].hex()   # sll v1,v0,2
    rom[o:o + 24] = struct.pack('>6I', 0x00402021, 0x03C02821,
                                0x0C000000 | ((sym['hud_loc'] >> 2) & 0x3FFFFFF), 0,
                                0x08000000 | ((0x800095F0 >> 2) & 0x3FFFFFF), 0)
    for ram, name in HOOKS.items():
        o = ram - RAM_DELTA
        tgt = sym[name]
        rom[o:o + 8] = struct.pack('>II', 0x08000000 | ((tgt >> 2) & 0x3FFFFFF), 0)

    fixed, cic, crc = rn64.fix_crc(bytes(rom))
    outp = os.path.join(OUT, 'nushi64_en.z64')
    open(outp, 'wb').write(fixed)
    total = sum(1 for e in entries)
    done = sum(1 for e in entries if e.get('en') and not e['en'].startswith('#'))
    report.insert(0, 'strings: %d, translated: %d, placed: %d, errors: %d, bank: %d ids, %d bytes, engine %d bytes'
                  % (total, done, placed, errors, len(bank), len(blob), len(binp)))
    open(os.path.join(OUT, 'report.txt'), 'w').write('\n'.join(report) + '\n')
    print('\n'.join(report[:30]))
    if want_bps:
        p = rpatch.bps_create(open(ROM_IN, 'rb').read(), fixed)
        open(os.path.join(OUT, 'nushi64_en.bps'), 'wb').write(p)
        print('bps', len(p))


if __name__ == '__main__':
    main()
