"""Check wheel test ISO against the preceding English flare build and PAL."""
import argparse
from pathlib import Path
import unittest

from b7_wheel import ASSET, MOVIES, Iso, br, lz, unpack


def decoded(raw):
    return lz.decompress(raw) if raw.startswith(b'1.\\.') else raw


def verify(source, europe, output):
    check = unittest.TestCase()
    with Iso(str(source)) as src, Iso(str(europe)) as pal, Iso(str(output)) as dst:
        for movie in MOVIES:
            path = '/MOVIE/' + movie + '.PSS'
            before, after = src.read_file(path), dst.read_file(path)
            check.assertEqual(len(before), len(after), path)
            check.assertTrue(br.remux(before, b'') == br.remux(after, b''), path)
            old, new, eu = [unpack(br.extract(m)) for m in (before, after, pal.read_file(path))]
            check.assertEqual(set(new), set(old) | {ASSET})
            for name, raw in new.items():
                if name in (ASSET, 'STAGE1A_BENJO.rh0', 'STAGE1A_1E.rh0'):
                    expected = decoded(eu[name])
                elif name in ('STAGE1A.JLE', 'STAGE1C.JLE'):
                    # Each plane is a 30-row grid with 80 eight-byte cells per row.
                    expected = bytearray(decoded(old[name]))
                    remote = decoded(eu[name])
                    for row in (6, 7, 36, 37, 66, 67):
                        start = 32 + row * 640 + 376
                        expected[start:start+16] = remote[start:start+16]
                elif raw == old[name]:
                    continue
                else:
                    expected = decoded(old[name])
                check.assertTrue(decoded(raw) == expected, f'{path} / {name}')
            print(f'{path} verified')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('flare_iso', 'pal_iso', 'wheel_iso'):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    verify(args.flare_iso, args.pal_iso, args.wheel_iso)
