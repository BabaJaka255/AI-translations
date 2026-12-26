"""Run with an unmodified European disc image."""
import struct
import sys

import b7_pal60_2q as yuri
from b7_pal60 import BOOT, Iso


def test(original):
    image = bytearray(original)
    yuri.apply(image)
    expected = bytearray(original)
    for address, old, new in [(0x334280, 30, 36), (0x334418, 1500, 1800)]:
        pos = address - yuri.BASE
        assert struct.unpack_from('<I', original, pos)[0] == 0x28420000 + old
        assert new * 25 == old * 30
        struct.pack_into('<I', expected, pos, 0x28420000 + new)
    assert image == expected
    for address in (0x334280, 0x334418, 0x33440c):
        damaged = bytearray(original)
        damaged[address - yuri.BASE] ^= 1
        before = bytes(damaged)
        try:
            yuri.apply(damaged)
        except ValueError:
            assert damaged == before
        else:
            raise AssertionError('unguarded 2Q patch')


if __name__ == '__main__':
    with Iso(sys.argv[1]) as iso:
        test(iso.read_file(BOOT))
    print('2Q instruction and guard checks passed')
