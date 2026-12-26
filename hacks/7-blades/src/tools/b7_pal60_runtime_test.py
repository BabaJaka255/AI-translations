"""Check caption buffer alternation, vibration code, regional limits and guards."""
import struct
import sys

from b7_pal60 import Iso, BOOT
import b7_pal60_disc as disc
import b7_pal60_3b as rumble
import b7_pal60_packets as packets


def test(original):
    image = disc.boot_image(original)

    def word(a):
        return struct.unpack_from('<I', image, a-0x1ff000)[0]

    def target(a):
        delta = struct.unpack_from('<h', image, a-0x1ff000)[0]
        return a + 4 + 4*delta

    assert word(0x2f3dd0) == 0x14450003
    assert target(0x2f3dd0) == 0x2f3de0
    assert word(0x2f3dd4) == 0x00a0802d
    assert word(0x2f3dd8) == 0x34028000
    assert word(0x2f3ddc) == 0x00a28021
    assert target(0x2f3dc4) == 0x2f3ed8
    assert word(0x2f3ecc) == 0x0c0f7f78
    assert word(0x2f3ed0) == 0x0000202d
    assert word(0x2f3ed4) == 0xaf90d194
    # Decoder -> final DMA tag -> writeback -> publication. The register
    # preserved by FlushCache still holds the selected packet on return.
    call = lambda pc: 0x0c000000 | (pc >> 2)
    assert word(0x38ea94) == call(0x2f3db8)
    assert word(0x2f3ec4) == call(0x3c2110)
    assert [word(0x3dfde0+4*i) for i in range(4)] == [0x24030064, 12, 0x03e00008, 0]
    # The display interrupt reads the pointer with the same cached alias.
    # It skips a null packet, then sends the address to GIF channel 2.
    assert word(0x38d1fc) == word(0x38c8a4) == 0x24040002
    assert word(0x38d200) == call(0x3df840) and word(0x3df840) == 0x24030010
    assert word(0x38ca50) == 0x8f85d194
    assert word(0x38ca54) == 0x10a00003 and target(0x38ca54) == 0x38ca64
    assert word(0x38ca5c) == call(0x3bfd78)
    assert word(0x4d8a18) == 0x1000a000
    assert word(0x3bfd84) == 0x00a0982d
    assert word(0x3bfe18) == 0xae130030 and word(0x3bfe38) == 0xae020000
    assert word(0x38d224) == call(0x3df870) and word(0x3df870) == 0x24030012
    assert word(0x38cae8) == call(0x38f328)
    # Feeding a second upgrade back to the reordering step is unsafe.
    try:
        packets.publish_after_writeback(bytearray(image))
    except ValueError:
        pass
    else:
        raise AssertionError('Second publication fix was accepted')
    assert word(0x348990) == 0x28620010
    assert target(0x348a84) == 0x348aa8
    assert target(0x348bc4) == 0x348bf4
    assert target(0x348be8) == 0x348a8c
    assert target(0x348a8c) == 0x348a9c
    assert word(0x348a7c) == word(0x348bbc) == 0x0c000000 | (0x348bcc >> 2)
    assert word(0x348aa0) == 0x08000000 | (0x3a54d8 >> 2)
    assert word(0x348aa4) == 0x24070006
    pulses = [i for i in range(1, 3601) if (5*i+2) % 36 < 5]
    assert pulses == [round(36*n/5) for n in range(1, 501)]
    for patch, address in [(packets, 0x2f3dd0), (packets, 0x3dfde0),
                           (rumble, 0x348a7c), (rumble, 0x348bb4)]:
        bad = bytearray(original)
        bad[address-0x1ff000] ^= 1
        before = bytes(bad)
        try:
            patch.apply(bad)
        except ValueError:
            assert bad == before
        else:
            raise AssertionError('Unexpected instructions accepted')


if __name__ == '__main__':
    with Iso(sys.argv[1]) as iso:
        test(iso.read_file(BOOT))
    print('Movie and 3B checks passed')
