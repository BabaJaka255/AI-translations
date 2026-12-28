"""Read an IPS independently of the writer and check it against the live translation."""
from argparse import ArgumentParser
import hashlib
import io
from pathlib import Path
import re
import struct
import sys
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'build'))
import cs_names
import field_signs
import knt2lib
from lzss import decompress, lo
import note_headings
import note_stamp
import paths
import postcard_regions
import text_rules as rules
import ui_font
import user_edits as u


def read_patch(original, patch):
    """This release uses ordered, disjoint records with a fully specified expansion."""
    f = io.BytesIO(patch)
    result = bytearray(original)
    end = 0

    def take(n):
        data = f.read(n)
        if len(data) != n:
            raise ValueError('Truncated IPS record')
        return data

    if take(5) != b'PATCH':
        raise ValueError('Not an IPS file')
    while (pos := take(3)) != b'EOF':
        offset = int.from_bytes(pos, 'big')
        size = int.from_bytes(take(2), 'big')
        if size:
            data = take(size)
        else:
            size = int.from_bytes(take(2), 'big')
            data = take(1) * size
        if not size or not end <= offset <= len(result) or offset + size > 0x200000:
            raise ValueError(f'Invalid record, overlap or uninitialized gap at {offset:#x}')
        end = offset + size
        result[offset:end] = data
    if f.read() or len(result) != 0x200000:
        raise ValueError('Unexpected trailing data or wrong ROM size')
    return bytes(result)


def encode(text, marked=True):
    body = re.sub(r'\{([0-9A-F]{2})\}', lambda m: chr(int(m[1], 16)), text)
    return (b'\xdf' if marked else b'') + body.replace('\n', '\xcc').encode('latin1') + b'\0'


def verify_text(rom, data):
    script, names, notes, fish = data
    en, labels = u.EN_USER, u.Z_USER
    rules.validate(data, en, labels, u.FD_USER, u.FISHERY_SHORT_USER, u.MAP_SHORT_USER)
    expected = {}
    for i, text in en.items():
        blob = encode(rules.dialogue(i, text), i not in rules.PLAYERS)
        if i in rules.POSTCARD:
            blob = blob.ljust(160, b'\0')  # entire source of the fixed-size SRAM copy
        expected[int(script[i]['rom'], 16)] = blob
    for p, (_, jp) in names.items():
        expected[p] = encode(labels[jp])
    for i, p in enumerate(notes):
        expected[p] = encode(rules.wrap_note(u.FD_USER[i]))

    assert len(expected) == 1003
    keys = sorted(expected)
    end = 0x188000
    for j, old in enumerate(keys):
        src, ptr, bank = struct.unpack_from('<HHH', rom, 0x180200 + j*6)
        assert src + 0x20000 == old and 0x8000 <= ptr and bank in (49, 50), hex(old)
        off = lo(bank, ptr)
        assert end <= off and off + len(expected[old]) <= (bank+1)*32768, hex(old)
        end = off + len(expected[old])
        assert rom[off:end] == expected[old], f'Content or padding mismatch at {old:#x}'
    assert struct.unpack_from('<HHH', rom, 0x180200 + len(keys)*6) == (65535, 0, 0)
    for j in range(128):
        size = 6 * sum(p < 0x28000 + j*256 for p in keys)
        assert struct.unpack_from('<H', rom, 0x180000 + j*2)[0] == size
    catches = {p: labels[names[p][1]] for p in fish if p in names}
    for bank, start, table in ((0x38, 0xCD00, u.FISHERY_SHORT_USER), (0x3F, 0x8000, u.MAP_SHORT_USER)):
        pos = lo(bank, start)
        sub = [(p, table[t]) for p, t in sorted(catches.items()) if t in table]
        assert len(sub) == len(table)
        ptr = start + len(sub)*4 + 2
        for p, short in sub:
            assert struct.unpack_from('<HH', rom, pos) == (p-0x20000, ptr)
            blob = encode(short)
            off = lo(bank, ptr)
            assert rom[off:off+len(blob)] == blob
            pos += 4
            ptr += len(blob)
        assert rom[pos:pos+2] == b'\0\0'
    for i, p in enumerate(fish):
        off = lo(0x33, 0x8000) + 512*i
        want = note_headings.strip(catches[p]) if i != 66 else b'\xff' * 512
        assert rom[off:off+512] == want, f'Heading for catch {i+1}'
    for i in range(6):
        off = lo(0x34, 0xB000 + 0x300*i)
        assert rom[off:off+704] == note_headings.strip(en[282+i], 176)
    print(f'{len(keys)} lookups ({len(en)} dialogue, {len(names)} labels, {len(notes)} notes), '
          f'{len(catches)} catch headings, both short-name lists and all six rankings verified.')


def verify_fields(rom, original):
    """Read back the relocated streams and check the visible shapes and unchanged scenery."""
    end = field_signs.DST
    for area, entry in enumerate(field_signs.TABLE):
        def field(image):
            addr, bank = struct.unpack_from('<HH', image, entry)
            pos = lo(bank, addr)
            data, size = decompress(image, pos)
            assert len(data) == 832*32
            return data, pos, size

        old, _, _ = field(original)
        data, at, size = field(rom)
        assert at == end and at + size <= field_signs.LIMIT
        end += size
        allowed = set()
        start, stride, _, ink, _ = field_signs.PLAQUES[area]
        for j, name in enumerate(('inn', 'fish', 'tackle')):
            top = start + 2*j
            tiles = (top, top+1, top+stride, top+stride+1)
            allowed.update(tiles)
            pic = field_signs.pixels(data, tiles)
            before = field_signs.pixels(old, tiles)
            for y, row in enumerate(pic):
                for x, v in enumerate(row):
                    if 2 <= x < 14 and 2 <= y < 14:
                        assert (v == ink) == (field_signs.ART[name][y-2][x-2] == '#'), (area, name)
                    else:
                        assert v == before[y][x]

        if area < 5:
            tiles, _, ink, stick = field_signs.DANGO[area]
            pic = field_signs.pixels(data, tiles)
            # The three round dumplings each span five lines. In Lake
            # the skewer shares the same palette entry as the dumplings.
            rows = field_signs.mask(pic, {ink, stick})
            widths = [0]*3 + [1, 3, 5, 5, 5, 3]*3 + [1]*4 + [0]*7
            assert [row.bit_count() for row in rows] == widths, f'Dango banner {area+1}'
            assert all(not row or (row + (row & -row)) & row == 0 for row in rows)
            allowed.update(tiles)
        else:
            for tile in field_signs.COAST:
                start = tile * 32
                assert data[start:start+32] == old[start:start+32], 'Coast flag changed'
        changed = {i for i in range(832) if data[i*32:i*32+32] != old[i*32:i*32+32]}
        assert changed <= allowed and len(changed) == (19 if area < 5 else 12), area
    print('18 plaques, five dango banners, Coast flag and unchanged field scenery verified.')


def verify_graphics(rom, original):
    verify_fields(rom, original)
    # Check the original artwork in the actual IPS output, including the
    # maker's stamp (遊 above YOU) in both rows of the postcard tileset.
    for start in (0x3AC80, 0x3AD80):
        assert rom[start:start+128] == original[start:start+128], 'Original postmark changed'
    assert rom[0x7FC0:0x7FDC] == original[0x7FC0:0x7FDC], 'Cartridge identity changed'
    assert rom[0x7FE0:0x8000] == original[0x7FE0:0x8000], 'Interrupt vectors changed'
    assert rom[0x28000:0x30000] == original[0x28000:0x30000], 'Source bank changed'

    # Preserve the native catch animation, including the line over the window.
    assert rom[0x8F24:0x9700] == original[0x8F24:0x9700], 'Catch routines changed'
    for pos in (lo(0x21, 0xD97D), lo(0x20, 0xCDE8)):
        _, size = decompress(original, pos)
        assert rom[pos:pos+size] == original[pos:pos+size], f'Tilemap changed at {pos:#x}'

    # Six regular areas and the extra Cave label all supply part of the top edge.
    for pos in (0x38000, 0x38060, 0x38180, 0x381E0, 0x38300, 0x38360, 0x39FE0):
        for p in range(pos, pos+96, 16):
            assert rom[p:p+2] == b'\xff\xff', f'Location frame gap at {p:#x}'
    font, _ = decompress(rom, lo(*ui_font.DST))
    for tile in range(0x160, 0x170):
        assert ui_font.get_px(font, tile)[0] == [3]*8, f'Window frame gap at tile {tile:#x}'

    for p, pattern in {
        0xF814: '2200e738ea',
        0xA409: 'a9002e8546a900c4', 0xA664: 'a900d0853ea93800',
        0xD143: '2280fd82', 0xD15B: '2240fb82', 0xD212: 'ade8113a293f00eb',
        0xD8D5: 'bf00c234', 0xE597: '22009e34', 0xE0DA: '22609e34', 0xF4CA: '22a09e34',
        0xE739: '22009f34', 0xF5E3: 'a926008516', 0xF68B: 'a926008516',
        0x129CA: '2200fd02', 0x129FF: '2200fd02', 0x12BE0: '2280ce38',
        0x17B00: 'e01a00f004', 0x17B40: 'bdc00cc9b000',
    }.items():
        assert rom.startswith(bytes.fromhex(pattern), p), f'Missing hook at {p:#x}'

    assert decompress(rom, lo(*cs_names.DST))[0] == cs_names.panels(original)
    assert rom.startswith(cs_names.role_tiles(), lo(0x34, 0xC400))
    pos = lo(*note_stamp.SRC)
    tiles = bytearray(decompress(original, pos)[0])
    note_stamp.redraw(tiles)
    assert decompress(rom, pos)[0] == tiles
    chars = postcard_regions.letters(u.EN_USER)
    for i, index in enumerate(postcard_regions.ORDER):
        p = lo(0x34, 0x9C00) + i*32
        codes = struct.unpack_from('<16H', rom, p)
        assert all(0xC0 <= t < 0xC0+len(chars) for t in codes)
        region = ''.join(chars[t-0xC0] for t in codes)
        assert region == u.EN_USER[index].split('\n')[0].ljust(16)
    print('Original catch routines, catch and postcard maps and continuous location frames verified.')
    print('Hooks, role tags, record stamp, postcard districts and original maker’s mark verified.')


def verify(patch, compare=None):
    orig = paths.check_rom()
    rom = read_patch(orig, patch)
    inv, checksum = struct.unpack_from('<HH', rom, 0x7FDC)
    assert checksum ^ inv == 65535 and sum(rom) % 65536 == checksum
    verify_text(rom, rules.sources(orig))
    verify_graphics(rom, orig)
    if compare:
        assert rom == compare.read_bytes(), 'Patched ROM differs from local build'
    print(f'{len(rom):,} bytes, checksum {checksum:04X}, CRC32 {zlib.crc32(rom):08X}, '
          f'SHA-1 {hashlib.sha1(rom).hexdigest()}')
    return rom


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('patch', type=Path)
    parser.add_argument('--compare', type=Path, help='Also require equality with this local .sfc build')
    args = parser.parse_args()
    verify(args.patch.read_bytes(), args.compare)
