"""Check the 448-line drawing paths against a European retail image."""
import struct
import sys

from b7_pal60 import BOOT, Iso, executable
from b7_pal60_disc import boot_image
import b7_pal60_feedback as feedback

BASE = feedback.BASE


def word(image, pc):
    return struct.unpack_from('<I', image, pc - BASE)[0]


def run(image, start, end, values):
    """Execute the integer subset used to prepare the two dynamic blits."""
    r = [0] * 32
    for index, value in values.items():
        r[index] = value
    for pc in range(start, end, 4):
        op = word(image, pc)
        rs, rt, rd = (op >> 21) & 31, (op >> 16) & 31, (op >> 11) & 31
        imm = op & 65535
        signed = (imm ^ 32768) - 32768
        lhs, rhs = r[rs], r[rt]
        if op >> 26 == 9:
            r[rt] = lhs + signed
        elif op >> 26 == 13:
            r[rt] = lhs | imm
        elif op >> 26 == 15:
            r[rt] = imm << 16
        elif op >> 26 == 0 and op & 63 in (0, 56):
            r[rd] = rhs << ((op >> 6) & 31)
        elif op >> 26 == 0 and op & 63 == 10:
            if not rhs:
                r[rd] = lhs
        elif op >> 26 == 0 and op & 63 == 35:
            r[rd] = lhs - rhs
        elif op >> 26 == 0 and op & 63 == 37:
            r[rd] = lhs | rhs
        elif op >> 26 == 0 and op & 63 == 42:
            r[rd] = int(lhs < rhs)
        elif op >> 26 == 0 and op & 63 == 45:
            r[rd] = lhs + rhs
        else:
            raise AssertionError(f'Unexpected operation {op:#x} at {pc:#x}')
        r[0] = 0
    return r


def coordinates(x, y):
    return (x << 4) | (y << 20)


def dynamic(image):
    for inset in range(-3, 224):
        r = run(image, 0x2da14c, 0x2da18c, {2: -1, 18: inset, 19: 87})
        n = max(0, inset)
        assert r[4:9] == [coordinates(n, n), coordinates(512-n, 448-n),
                          coordinates(1792, 1824), coordinates(2304, 2272), 87]
    for slot in (0x2e2470, 0x2e247c):
        for expand in (0, 1, 8, 12, 127, 255):
            for gray, alpha in ((0, 0), (63, 128), (128, 77), (255, 255)):
                r = run(image, slot, slot + 4, {17: expand, 18: gray, 19: alpha})
                r = run(image, 0x2e2480, 0x2e24c8, dict(enumerate(r)))
                assert r[2] == coordinates(511, 447)
                assert r[3] == coordinates(1791-expand, 1823-expand)
                assert r[5] == coordinates(2303+expand, 2271+expand)
                assert r[6] == (alpha << 24) | (gray * 0x010101)


def geometry(image):
    def imm(pc):
        return word(image, pc) & 65535

    assert imm(0x2f40cc) * 256 == 512 * 448 * 2 == word(image, 0x49e418) * 8192
    for start in (0x20afec, 0x21877c):
        assert imm(start) == 447
        assert 65536 - imm(start+108) == 0x720
        assert imm(start+132) == 512 and imm(start+140) == 448
        assert (word(image, start+144) >> 21) & 31 == 1
    assert imm(0x2ebb30) == 511 * 16 and imm(0x2ebb3c) == 447 * 16
    assert imm(0x2e04c4) == 224 and imm(0x2e0528) == 448
    assert (imm(0x2e053c) & ~3) + 4 == 448
    assert imm(0x2df584) - 0x720 == 404
    assert imm(0x2df58c) - 0x720 == 340
    assert imm(0x2df5f4) == imm(0x2df584)
    assert imm(0x2df5e8) + 0x700 + 16 - 0x720 == 436
    assert 256 + imm(0x2df9a0) - 32 == (340 + 404) // 2

    # Digit count, normal size and each integer step of the milestone pulse.
    scale, origin = (struct.unpack('<f', struct.pack('<I', imm(pc) << 16))[0]
                     for pc in (0x3bc734, 0x3bc944))
    for digits in range(1, 7):
        for pulse in range(17):
            width = digits * (20 + pulse)
            x = int(origin - width * scale)
            y = imm(0x3bc950) + 16 - pulse - 0x720
            assert x >= 176 and x + width <= 412
            assert 16 <= y <= 32
    assert imm(0x3bc954) + 16 - 0x720 == 56
    assert (imm(0x3bc8f4) - 0x7000) // 16 == 348
    assert (imm(0x3bc90c) - 0x7000) // 16 == 412
    assert (imm(0x3bc8f0) - 0x7200) // 16 == 52
    assert (imm(0x3bc908) - 0x7200) // 16 == 82


def test(original):
    pcs = [pc for pc, _, _ in feedback.EDITS]
    assert len(set(pcs)) == len(pcs)
    for image in (executable(original, stage=None), boot_image(original)):
        assert len(image) == len(original)
        for pc, old, new in feedback.EDITS:
            assert old != new and word(original, pc) == old and word(image, pc) == new
        geometry(image)
        dynamic(image)
    prior = bytearray(image)
    for pc, old, _ in feedback.EDITS:
        struct.pack_into('<I', prior, pc-BASE, old)
    for addr in [*pcs, 0x49e408, 0x20b070, 0x218800, 0x2da18c, 0x2e246c, 0x2f40c4, 0x3bc938]:
        bad = bytearray(prior)
        bad[addr - BASE] ^= 1
        before = bytes(bad)
        try:
            feedback.apply(bad)
        except ValueError:
            assert bad == before
        else:
            raise AssertionError(f'Damaged input accepted at {addr:#x}')
    feedback.apply(prior)
    assert prior == image
    print(len(pcs), 'guarded drawing changes, both blits and HUD geometry passed')


if __name__ == '__main__':
    with Iso(sys.argv[1]) as iso:
        test(iso.read_file(BOOT))
