"""Verify that the 2D drawing pass tests the same depth range the game clears."""
import struct
import sys

from b7_pal60 import BOOT, Iso, executable
from b7_pal60_disc import boot_image

BASE = 0x1ff000
STAGE = 0x49e3f8
MOVIE = 0x49e3d0
PACKET = 0x2f2264


def table(image, address):
    return struct.unpack_from('<10I', image, address - BASE)


def zbuf(image, address=PACKET):
    # Emulate just the constant construction before the GS register write.
    _, load, shift1, fmt, shift2, page, call, reg = struct.unpack_from(
        '<8I', image, address - BASE)
    assert load == 0x24060001 and shift1 == shift2 == 0x63438
    assert fmt == 0x34c60100 and page >> 16 == 0x34c6
    assert call >> 26 == 3 and reg == 0x2405004e
    return ((load & 0xffff) << 32) | ((fmt & 0xffff) << 16) | (page & 0xffff)


def check_layout(image, height):
    _, _, _, width, h, _, _, _, second, clear = table(image, STAGE)
    assert (width, h) == (512, height)
    assert second == width * h * 2 // 8192 and clear == 2 * second
    assert zbuf(image) == (0x101000000 | clear)
    return clear


def test(original):
    assert check_layout(original, 512) == 128
    before = bytes(original)
    for image in (executable(original, stage=None), boot_image(original)):
        assert check_layout(image, 448) == 112
        assert table(image, MOVIE)[3:5] == (640, 448)
        assert table(image, MOVIE)[8:] == (70, 140)
        # Recreate the old mismatch to verify the exact symptom boundary.
        shown_rows = 448 - (128 - 112) * 8192 // (4 * 512)
        assert shown_rows == 384
        bad = bytearray(image)
        bad[0x2f2278 - BASE] = 128
        try:
            check_layout(bad, 448)
        except AssertionError:
            pass
        else:
            raise AssertionError('Mismatched ZBUF page accepted')
    assert original == before
    for address in (*range(PACKET, PACKET + 32, 4), *range(STAGE, STAGE + 40, 4)):
        damaged = bytearray(original)
        damaged[address - BASE] ^= 1
        before = bytes(damaged)
        try:
            executable(damaged, stage=None)
        except ValueError:
            assert damaged == before
        else:
            raise AssertionError('Unexpected source accepted at %#x' % address)


if __name__ == '__main__':
    with Iso(sys.argv[1]) as source:
        test(source.read_file(BOOT))
    print('Gameplay, movie and overlay depth layouts and source guards passed')
