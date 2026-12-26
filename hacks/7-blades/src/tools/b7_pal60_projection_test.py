"""Check the full-screen viewport and the neighboring M1 guard together."""
import struct
import sys
from b7_pal60 import Iso, BOOT
from b7_pal60_disc import boot_image
import b7_pal60_projection as projection


def test(original):
    image = boot_image(original)
    def words(a, n):
        return struct.unpack_from('<%dI' % n, image, a-projection.BASE)

    assert words(0x38c68c, 2) == (0x08000000 | (0x38cff8 >> 2), 0)
    assert words(0x38c694, 5) == (0x3c0143e0, 0x44817000, 0x3c014360, 0x080e7a6e, 0x44818000)
    assert words(0x38c6a8, 1) == (0x02c0382d,)
    for addr, tail in projection.SITES.items():
        assert words(addr+24, 1) == (0x0c000000 | (projection.STUB >> 2),)
        for j, expected in enumerate((0.8, 0.95)):
            load = words(addr+32+j*4, 1)[0]
            assert load >> 16 == 0xc78c+j
            value = struct.unpack_from('<f', image, 0x520b70+(load & 65535)-65536-projection.BASE)[0]
            assert abs(value-expected) < 1e-6
        assert words(addr+24+4*len(tail), 2) == (0x0c0e7a7c, 0)
    for addr in (*projection.SITES, projection.STUB, 0x51ba4c, 0x518db4):
        bad = bytearray(original)
        bad[addr-projection.BASE] ^= 1
        bad[0x38c648-projection.BASE:0x38c650-projection.BASE] = struct.pack('<II',0x10000017,0x0260502d)
        before = bytes(bad)
        try:
            projection.apply(bad)
        except ValueError:
            assert bad == before
        else:
            raise AssertionError('Unrecognized projection accepted')


if __name__ == '__main__':
    with Iso(sys.argv[1]) as iso:
        test(iso.read_file(BOOT))
    print('Projection and M1 adjacency passed')
