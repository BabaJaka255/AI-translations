"""Check the HUD test disc and PAL English tutorial records."""
import argparse
from collections import defaultdict
from pathlib import Path
import struct
import sys

from b7_hud import Iso, bp, br, NAMES, tutorial
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'code/subtitle'))
from gen_data import wrap


def check_messages(elf, pal):
    for start, count, base, rows in ((0x303b20, 84, 0x402878, 81),
                                      (0x3038b0, 77, 0x402d88, 68)):
        expected = defaultdict(list)
        for i in range(rows):
            key, address = struct.unpack_from('<II', pal, base+16*i-0x1ff000)
            offset = address-0x1ff000
            text = pal[offset:pal.index(b'\0', offset)].decode('cp932')
            expected[key].append('$/'.join(wrap(text)).encode('cp932'))
        seen = defaultdict(int)
        for i in range(count):
            key, address = struct.unpack_from('<iI', elf, start+8*i)
            if key < 0:
                continue
            offset = address - (0x3dc000 if address >= 0x6d3200 else 0x1ff000)
            text = elf[offset:elf.index(b'\0', offset)]
            choices = expected[key]
            if text != choices[min(seen[key], len(choices)-1)]:
                raise ValueError(f'Unexpected tutorial message at record {i}')
            seen[key] += 1
        if any(seen[k] < len(v) for k, v in expected.items()):
            raise ValueError('Missing PAL message')
        print(f'Checked {rows} PAL records')


def check_items(iso):
    archive = None
    count = 0
    for entry in iso.files():
        if entry.path == '/EFF/PEACE.NCB':
            payload = iso.read_file(entry)
        elif entry.path.endswith('.PSS') and '_' in entry.path:
            payload = br.extract(iso.read_file(entry))
        else:
            continue
        item = next(payload[o:o+s] for n, o, s in bp.ncb_list(payload) if n == 'item.r')
        if archive is None:
            archive = item
        if item != archive:
            raise ValueError(entry.path)
        count += 1
    if count != 67:
        raise ValueError('Missing HUD archives')
    print(f'Checked {count} item archives')
    return {n: raw for n, _, raw in bp.r_unpack(archive)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('wheel_iso', 'europe_iso', 'hud_iso'):
        parser.add_argument(arg)
    args = parser.parse_args()
    with Iso(args.wheel_iso) as source, Iso(args.europe_iso) as europe, Iso(args.hud_iso) as result:
        elf = result.read_file('/SLPM_650.08')
        if tutorial(source.read_file('/SLPM_650.08')) != elf:
            raise ValueError('Unexpected executable')
        check_messages(elf, europe.read_file('/SLES_501.09'))
        before, after = check_items(source), check_items(result)
        if before.keys() != after.keys() or {n for n in before if before[n] != after[n]} != set(NAMES):
            raise ValueError('Unexpected item changes')
