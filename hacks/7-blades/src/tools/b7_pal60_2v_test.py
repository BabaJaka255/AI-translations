"""Check the two 2V cue gates and rejection of unexpected code."""
import struct
import sys

from b7_pal60 import Iso, BOOT
import b7_pal60_2v as cues


def test(original):
    image = bytearray(original)
    cues.apply(image)
    expected = bytearray(original)
    for cap, trigger in ((0x340020, 0x3400cc), (0x3402fc, 0x3403a4)):
        for addr, op in ((cap, 0x28620000), (trigger, 0x28420000)):
            offset = addr - cues.BASE
            assert struct.unpack_from('<I', original, offset)[0] == op + 90
            assert struct.unpack_from('<I', image, offset)[0] == op + 108
            expected[offset] = 108
            bad = bytearray(original)
            bad[offset] ^= 1
            before = bytes(bad)
            try:
                cues.apply(bad)
            except ValueError:
                assert bad == before
            else:
                raise AssertionError(f'2V guard failed at {addr:#x}')
    assert image == expected


if __name__ == '__main__':
    with Iso(sys.argv[1]) as iso:
        test(iso.read_file(BOOT))
    print('Both 2V cue gates and guard checks passed')
