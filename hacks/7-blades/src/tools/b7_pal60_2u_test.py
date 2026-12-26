"""Verify the 2U sky timing and reject unexpected input without partial edits."""
import math
import struct
import sys

from b7_pal60 import Iso, BOOT
import b7_pal60_2u as sky


def test(original):
    image = bytearray(original)
    sky.apply(image)
    for old, new, seconds in zip(struct.unpack('<ff', original[sky.RATES]),
                                 struct.unpack('<ff', image[sky.RATES]), (180, 90)):
        assert math.isclose(old * 50, new * 60, rel_tol=1e-6)
        assert math.isclose(new * 60 * seconds, 1, rel_tol=1e-6)
    image[sky.RATES] = original[sky.RATES]
    assert image == original
    for offset in (sky.ROUTINE.start, sky.RATES.start, sky.RATES.start + 4):
        bad = bytearray(original)
        bad[offset] ^= 1
        before = bytes(bad)
        try:
            sky.apply(bad)
        except ValueError:
            assert bad == before
        else:
            raise AssertionError('2U signature failure')


if __name__ == '__main__':
    with Iso(sys.argv[1]) as iso:
        test(iso.read_file(BOOT))
    print('2U sky rates and guard checks passed')
