"""Regression checks for the two door animation routines."""
import struct
import sys
from b7_pal60 import Iso, BOOT
import b7_pal60_doors as doors


def test(original):
    image = bytearray(original)
    doors.apply(image)

    def imm(address):
        return struct.unpack_from('<h', image, address-doors.BASE)[0]

    assert all(imm(a) == 20 for a in (0x3162a0, 0x3162bc, 0x31e704,
                                       0x31e710, 0x31e72c, 0x31e778))
    assert imm(0x31630c) == 21
    assert imm(0x31660c) == imm(0x31edd4) == 19
    for start, step, bias in ((0x31628c, 0x3162c8, 0x3162dc),
                              (0x31e6fc, 0x31e738, 0x31e74c),
                              (0x31e7b8, 0x31e7c8, 0x31e7e0),
                              (0x31e83c, 0x31e84c, 0x31e864)):
        for sign in (-1, 1):
            angles = [sign * (imm(step+16) - imm(step)*(tick+imm(bias)))
                      for tick in range(imm(start), 20)]
            assert angles == [sign*n for n in range(14336, -1, -2048)]
    # Player movement switches to collision checks at 14 and exits at 21.
    for handoff, end in ((0x316428, 0x3165b8), (0x31e9a4, 0x31ed84)):
        assert (imm(handoff), imm(end)) == (14, 21)
    assert sum(a != b for a, b in zip(image, original)) == 31
    for start, end, _ in doors.BLOCKS:
        bad = bytearray(original)
        bad[end-doors.BASE-1] ^= 1
        snapshot = bytes(bad)
        try:
            doors.apply(bad)
        except ValueError:
            assert bad == snapshot
        else:
            raise AssertionError('Unrecognized door routine accepted')


if __name__ == '__main__':
    with Iso(sys.argv[1]) as iso:
        test(iso.read_file(BOOT))
    print('Door animation and guard checks passed')
