"""Regression checks for the PAL bridge retiming, using a local European ISO."""
import argparse
import math
import struct
from pathlib import Path

import b7_pal60_bridge as bridge
from b7_pal60 import BOOT, Iso


def test(original):
    data = bytearray(original)
    bridge.apply(data)

    def word(pc):
        return struct.unpack_from('<I', data, pc-bridge.BASE)[0]

    def imm(pc):
        return struct.unpack_from('<h', data, pc-bridge.BASE)[0]

    def fp(addr):
        return struct.unpack_from('<f', data, addr-bridge.BASE)[0]

    assert imm(0x2fddf8) == -30
    assert [imm(0x2fe710+12*i) for i in range(13)] == [
        11, 20, 30, 41, 50, 60, 71, 80, 90, 101, 110, 120, 131]
    assert word(0x2fe7dc) == 0x0083001b and word(0x2fe7e4) == 0x0000b012
    assert [imm(0x2fe710+12*i)//imm(0x2fe7cc) for i in range(13)] == list(range(1, 14))
    assert [imm(i) for i in (0x2fdee0, 0x2fdef4, 0x2fdf08)] == [60]*3
    assert [imm(i) for i in (0x2fdf18, 0x2fdfbc)] == [61, 121]
    for i, site in enumerate((0x2fdf28, 0x2fdf08, 0x2fdfc4, 0x2fdf20, 0x2fe054), 1):
        assert imm(site) == i * imm(0x2fe060) == i * 30
    assert imm(0x2fdec8) == 150
    assert [imm(i) for i in (0x2fdeb4, 0x2fdef8, 0x3003f0)] == [30, 30, 31]
    for i, pc in enumerate((0x3003fc, 0x300410, 0x300474, 0x3004a0)):
        w = struct.unpack('<f', struct.pack('<I', imm(pc)<<16))[0]
        factor = fp(0x51a880+4*i)
        assert math.isclose((1+w)*factor, 1, abs_tol=1e-6)
        assert abs((w*factor)**30 - (0.8, 0.9)[i%2]**25) < 0.0005
    assert imm(0x2fe8c0) == 960
    assert imm(0x3b65f4) == 30
    for pc in (0x2fe710, 0x51a88c):
        invalid = bytearray(original)
        invalid[pc-bridge.BASE] ^= 1
        before = bytes(invalid)
        try:
            bridge.apply(invalid)
        except ValueError:
            assert invalid == before
        else:
            raise AssertionError('Unexpected bridge image accepted')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('europe', type=Path)
    with Iso(str(parser.parse_args().europe)) as disc:
        test(disc.read_file(BOOT))
    print('Bridge checks passed')
