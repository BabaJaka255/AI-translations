"""Check a release ISO against the clean Japanese disc and the merged scripts.

Usage: python3 tools/verify_release.py CLEAN.iso EN.iso [tools/verify_pairs.json]
This reads the finished disc. It does not require the build directory or a report.
"""
import argparse
from collections import Counter
import hashlib
import json
import re
from pathlib import Path
import struct
import sys
import unicodedata

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'toolkit')]
import c3_gfx
import c3_records
import c3_title
import c3tex
from c3_glyphs import CTRL, NARROW_CHARS, NARROW_MAP, NARROW_OFFSET, encode, narrow_label, sjis
from c3font import idx, table
from c3pac import MemberSums, file_sums, lzs_decompress, pac_read
from rhtk import ps2

DELTA = 0x10f000
CLEAN_SHA1 = '4fa209d0a691238593adcd4738096c5bd7c5fdcd'
FILES = {'/SLPM_623.22', '/ALLDATA.PAC', '/ONETEX.PAC', '/PAC/CN3.PAC', '/PAC/LAYOUT.PAC'}


def unpack(data):
    return lzs_decompress(data) if data.startswith(b'LZS\0') else data


def native(data):
    return unicodedata.normalize('NFKC', data.rstrip(b'\0').decode('cp932'))


def read_script(block):
    return json.loads((HERE.parent / 'script' / f'{block}.json').read_text('utf-8'))['entries']


def check_controls(records):
    def signature(s):
        ordered = []
        params = []
        for command in CTRL.findall(s):
            # Numeric substitutions can be reordered in English. Both
            # zero-padded and currency parameters still consume one index.
            if re.fullmatch(r'/[GQ]?[0-9]', command):
                params.append('/' + command[-1])
            elif command.startswith('/I'):
                params.append(command)
            elif command.startswith(('%', '/m', '/s', '/i', '/k', '/g', '/f')):
                # A translation can add pages, move regular pauses and
                # replace automatic /kA with manual /kB. Preserve all
                # required actions, speaker changes and printf arguments.
                if command not in ('/s00', '/kB', '/kA'):
                    ordered.append(command)
        return ordered, sorted(params)

    for e in records:
        if e.get('skip') or not e.get('en'):
            continue
        assert signature(e['jp']) == signature(e['en']), f"Changed controls at #{e['id']}"
        if e['jp'].endswith(('/kA', '/kB')):
            assert e['en'].endswith('/kB'), f"Missing wait at #{e['id']}"


def check_program(original, elf, entries, pairs):
    assert len(original) == len(elf)
    assert len(pairs) == 488 and len(set(pairs.values())) == len(pairs)
    count = 0
    for e in entries:
        if e.get('skip') or not e.get('en'):
            continue
        off = int(e['offset'], 16)
        data = encode(e['en'], {} if e.get('nopairs') else pairs, e.get('talk'))
        if e['id'] in NARROW_MAP:
            data = narrow_label(e['en'])
        assert not e.get('repoint') and len(data) <= e['length'], e['id']
        if 673 <= e['id'] <= 698:
            # Daily Report converts each line break into a space.
            assert e.get('talk') and ' /n' not in e['en'], e['id']
        assert not re.search(rb"/[nrNp][0-9]", data), e['id']
        assert elf.startswith(data + b'\0', off), f"ELF #{e['id']} at {off:#x}"
        for p in e.get('pointers', []):
            assert struct.unpack_from('<I', elf, int(p, 16))[0] == off + DELTA, p
        count += 1
    assert count == 1572, count
    labels = {int(e['offset'], 16): e for e in entries}
    for off in c3_records.MAP_LABELS:
        label = labels[off]
        assert label['en'] and not label.get('skip') and label['field'] == 64
        assert original.startswith(label['jp'].encode('cp932') + b'\0', off)
        assert original[off+64:off+136] == elf[off+64:off+136], hex(off)
    assert table(original, 'name') == table(elf, 'name')
    for font in ('small', 'large', 'talk'):
        glyphs = table(elf, font)
        for c in NARROW_CHARS:
            alt = sjis(c) + NARROW_OFFSET
            assert alt not in pairs.values() and glyphs[idx(alt)][0] != 255, (font, c)
            if font == 'small' and c.isdigit():
                assert 0 < glyphs[idx(alt)][3] <= 7, c
    for off, value in [(0x420be8, 'Vil.'), (0x425a90, '¥0')]:
        assert elf.startswith(encode(value, pairs) + b'\0', off)
    assert native(elf[0x4238c8:0x423902]).strip() == 'The Conveni 3  Owner Data'
    assert original[0x4238b0:0x4238c8] == elf[0x4238b0:0x4238c8]  # card ID
    assert struct.unpack_from('<II', elf, 0x51ff0) == (0x0c06f7ea, 0x24040000)
    assert struct.unpack_from('<4I', elf, 0x8ebcc) == (0x3844012c, 0, 0x10600074, 0xae22000c)
    # The confirmation fix must not alter which calls are eligible, their
    # illustrations, the unanswered timeout or the consequences of a call.
    for start, end in ((0x18e338, 0x18fc40), (0x35a208, 0x35a340),
                       (0x538b80, 0x538d14), (0x19d868, 0x19dbd0), (0x19dbd4, 0x19ddc8)):
        assert original[start-DELTA:end-DELTA] == elf[start-DELTA:end-DELTA], hex(start)
    for pos in (0x57d08, 0x57f40, 0x5a7c0):
        assert struct.unpack_from('<8I', elf, pos) == (
            0x26100001, 0xa2240000 if pos == 0x5a7c0 else 0, 0x92040000, 0,
            0x10800003, 0xa2200001, 0x1000000a, 0x26310001)
    assert pairs[' '] == 0x889f
    assert struct.unpack_from('<14I', elf, 0xaf400) == (
        0x5447000b, 0xa0830000, 0x80a20001, 0x304200df, 0x54460007, 0xa0830000,
        0x24020088, 0xa0820000, 0x2402009f, 0xa0820001,
        0x24840001, 0x24a50001, 0x24840001, 0x24a50001)
    assert struct.unpack_from('<I', elf, 0x113e38 - DELTA)[0] == 0x10000005
    # The keyboard retains all character rows, including the end marker.
    def rows(data):
        return list(struct.iter_unpack('<iI', data[0x23ebb8:0x23efe8]))

    keys = rows(elf)
    assert Counter(keys) == Counter(rows(original)) and keys[-1] == (-1, 0)
    labels = []
    for _, ptr in keys[:-1]:
        off = ptr - DELTA
        assert original[off:off+34] == elf[off:off+34], hex(ptr)
        if len(labels) < 5:
            labels.append(native(elf[off:off+34]).rstrip())
    assert ''.join(labels) == 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz1234567890'
    assert struct.unpack_from('<15H', elf, 0x23efe8) == (0, 9, 12, 19, 26, 33, 59, 86, 100, 105, 117, 122, 126, 132, 134)
    print(f'{count} in-place strings, pointers, card labels, keyboard and display instructions passed')


def check_sums(name, original, elf, data0, data, old, new):
    a = MemberSums(original, name, data0)
    b = MemberSums(elf, name, data)
    assert a.names == b.names and a.sites == b.sites
    if name == 'ONETEX':
        events = [i for i, filename in enumerate(a.names) if filename.startswith(b'event')]
        assert events == list(range(20, 221))
        changed = {i for i in events if old[i] != new[i]}
        assert len(changed) == 134
        # These panels only contain decorative storefront or poster lettering.
        assert changed.isdisjoint({21, 38, 39, 168, 186, 220})
        assert a.names[219:221] == [b'event75000.ext', b'event75200.ext']
        assert old[219] == new[219]  # retail placeholder for a LAWSON-only event
    for i, (x, y) in enumerate(zip(old, new, strict=True)):
        # The unused temporary file has a stale size on the retail disc.
        # Preserve both the file and the original table entry as-is.
        if name == 'CN3' and i == 14:
            assert a.names[i] == b'cn3.tmp' and x == y
            for off in a.sites[i]:
                assert original[off:off+12] == elf[off:off+12]
            continue
        a.verify(i, x)
        b.verify(i, y)


def check_scenarios(old, new, entries, program, pairs):
    before = {k: unpack(m) for k, m in enumerate(old)}
    bounds = c3_records.validate(before, entries)
    assert len(bounds) == 15113
    expected = {k: bytearray(v) for k, v in before.items()}
    fields = {}
    reports = {p for p, _, role in c3_records.fields(0) if role == 'report'}
    for e in entries:
        if e.get('skip'):
            continue
        lead = e.get('lead', 0)
        for m, offset, cap in e['where']:
            pos = int(offset, 16)
            if m in c3_records.SCENARIOS and pos in reports:
                assert ' /n' not in e['en'], e['id']
            first = pos - lead
            limit = pos + bounds[m, pos]
            assert cap == bounds[m, pos] - 1, (m, offset)
            year = before[m][first:pos].decode('ascii').strip()
            data = encode(e['en'].replace('{y}', year), {} if e.get('nopairs') else pairs)
            assert not re.search(rb"/[nrNp][0-9]", data), (m, offset)
            assert len(data) < limit - first, (m, offset)
            expected[m][first:limit] = data.ljust(limit - first, b'\0')
            fields[m, pos] = e
    for m, blob in enumerate(new):
        actual = unpack(blob)
        if actual != expected[m]:
            at = next((i for i, (x, y) in enumerate(zip(actual, expected[m])) if x != y), len(actual))
            raise AssertionError(f'CN3 member {m} mismatch at {at:#x}')
    labels = {e['id']: e for e in program}
    for m, ids in c3_records.MENU.items():
        for pos, i in zip((0x10bc8, *c3_records.GOALS), ids, strict=True):
            for language in ('jp', 'en'):
                assert fields[m, pos][language] == labels[i][language], (m, hex(pos), i)
    print(f'{len(fields)} CN3 fields, all surrounding bytes and {len(c3_records.MENU)} scenarios passed')


def check_event_art(i, x, y):
    # Check index bytes against the Japanese image. For ordinary product
    # and sold-out panels, only the main sign can change. Everything else,
    # including the product photo, must survive intact.
    if 47 <= i <= 121 or 158 <= i <= 163:
        region = (15, 127, 99, 226) if i <= 121 else (19, 132, 127, 214)
        before, after = c3tex.tim_image(x), c3tex.tim_image(y)
        before.paste(after.crop(region), region)
        assert before.tobytes() == after.tobytes(), (i, 'outside main sign')
        return

    # Other compositions vary by scene. Protect the background lettering
    # in the shop photo, window, fascia and doorway. The slanted placard
    # in 169 leaves two separate areas of the entrance visible.
    windows = {
        (26, 37): ((101, 192, 135, 212),),
        (122, 122): ((2, 114, 17, 144),),
        (167, 167): ((108, 115, 204, 132),),
        (169, 169): ((140, 88, 205, 150), (205, 88, 238, 110)),
        (171, 172): ((150, 125, 245, 180),),
        (178, 179): ((155, 90, 240, 120),),
        (184, 185): ((270, 40, 348, 60),),
    }
    for (start, end), areas in windows.items():
        if start <= i <= end:
            before, after = c3tex.tim_image(x), c3tex.tim_image(y)
            for area in areas:
                assert before.crop(area).tobytes() == after.crop(area).tobytes(), (i, area)
            break


def check_pictures(name, old, new, edits):
    targets = {(e['member'], e['tim']) for e in edits if e['pac'] == name}
    expected = {m for m, k in targets}
    if name == 'ALLDATA':
        expected.update((c3_title.EB_MEMBER, c3_title.MEMBER, 51))
    changed = {i for i, (x, y) in enumerate(zip(old, new, strict=True)) if x != y}
    assert changed == expected, (name, changed ^ expected)
    if name == 'ONETEX':
        for i in changed:
            x, y = old[i], new[i]
            info = c3tex.tim_parse(x)
            a = info['img_off']
            b = a + info['img_len']
            assert len(x) == len(y) and x[:a] == y[:a] and x[b:] == y[b:], i
            check_event_art(i, x, y)
    else:
        # Check both copies of the title, including the one the game displays.
        eb, tex = new[c3_title.EB_MEMBER], new[c3_title.MEMBER]
        assert eb[c3_title.EB_TEX:] == tex + b'\0' * (-len(tex) % 4)
        assert struct.unpack_from('<I', eb, c3_title.EB_LEN)[0] == len(eb) - c3_title.EB_TEX
        before = c3_title.to_image(unpack(old[c3_title.MEMBER]))
        after = c3_title.to_image(unpack(tex))
        assert before.tobytes() != after.tobytes(), 'missing title subtitle'
        before.paste(after.crop(c3_title.BOX), c3_title.BOX)
        assert before.tobytes() == after.tobytes(), 'title art outside subtitle'
        # The loop below checks all unregistered TIMs byte for byte. Keep
        # these five shop textures out of the list of permitted edits.
        assert 26 not in changed
        assert targets.isdisjoint({(27, k) for k in (42, 43, 50, 58)})
        for m in changed - {c3_title.EB_MEMBER, c3_title.MEMBER}:
            expected_data, actual = bytearray(unpack(old[m])), unpack(new[m])
            # Only registered image planes and the font atlas can change.
            # This also protects the TIM palettes and texture directories.
            for k, (base, _) in enumerate(c3tex.tex_entries(expected_data)):
                if m != 51 and (m, k) not in targets:
                    continue
                info = c3tex.tim_parse(expected_data, base)
                a = info['img_off']
                b = a + info['img_len']
                if (m, k) in targets:
                    assert expected_data[a:b] != actual[a:b], (m, k)
                expected_data[a:b] = actual[a:b]
            assert expected_data == actual, m
    print(f'{name} artwork and checksums passed ({len(changed)} changed members)')


def check_layouts(old, new):
    assert old[0] == new[0] and len(new) == len(old) == 21
    for i in range(1, 21):
        x, y = unpack(old[i]), unpack(new[i])
        assert len(x) == len(y) == 0x3058
        assert x[:0x3016] == y[:0x3016] and x[0x3056:] == y[0x3056:]
        assert native(y[0x3016:0x3036]) == 'Layout ' + native(x[0x3016:0x3036])[-2:]
        assert native(y[0x3036:0x3056]) == ('Hamster' if native(x[0x3036:0x3056]) else '')
    print('20 preset layouts passed')


def main():
    if not __debug__:
        sys.exit('Run verification without -O or PYTHONOPTIMIZE')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('release')
    parser.add_argument('pairfile', nargs='?', type=Path, default=HERE / 'verify_pairs.json')
    args = parser.parse_args()
    sha = hashlib.sha1()
    with open(args.source, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            sha.update(chunk)
    assert sha.hexdigest() == CLEAN_SHA1, 'Expected the clean SLPM-62322 ISO'
    pairs = json.loads(args.pairfile.read_text('utf-8'))
    program, scenarios = read_script('elf'), read_script('cn3')
    check_controls(program + scenarios)
    edits = c3_gfx.load_edits()
    with ps2.Iso(args.source) as src, ps2.Iso(args.release) as dst:
        names = [x.path for x in src.files()]
        assert len(names) == 80 and names == [x.path for x in dst.files()]
        assert {n for n in names if src.read_file(n) != dst.read_file(n)} == FILES
        print('Disc file list and 75 untouched files passed')
        original, elf = src.read_file('SLPM_623.22'), dst.read_file('SLPM_623.22')
        check_program(original, elf, program, pairs)
        for path in sorted(FILES - {'/SLPM_623.22'}):
            name = Path(path).stem
            data0, data = src.read_file(path), dst.read_file(path)
            old, new = pac_read(data0), pac_read(data)
            if name != 'LAYOUT':
                check_sums(name, original, elf, data0, data, old, new)
            if name in ('CN3', 'LAYOUT'):
                sites = (0x2839a4, 0x34b114, 0x34b264) if name == 'CN3' else (0x2839d4,)
                for exe, archive in [(original, data0), (elf, data)]:
                    triple = file_sums(archive)
                    for v in sites:
                        assert struct.unpack_from('<III', exe, v - DELTA) == triple, (name, hex(v))
            if name == 'LAYOUT':
                check_layouts(old, new)
            elif name == 'CN3':
                check_scenarios(old, new, scenarios, program, pairs)
            else:
                check_pictures(name, old, new, edits)
    print('Release verification passed')


if __name__ == '__main__':
    main()
