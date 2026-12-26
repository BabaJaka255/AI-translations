"""Correct full-screen perspective without changing camera motion or HUD art."""
import struct

BASE = 0x1ff000
STUB = 0x38c694
HEADER = (0x3c014400, 0x44816000, 0x3c014380, 0x44817800,
          0x46006386, 0x46006346, 0x0c0e7a6e, 0x46007c06)
SITES = {
    0x224840: (0xc78c8244, 0x3c013f80, 0x44816800, 0x0c0e7a7c, 0),
    0x2ef970: (0x3c013f40, 0x44816000, 0x0c0e7a7c, 0x4600a346),
    0x3b5aac: (0x3c013f40, 0x44816000, 0x3c013f80, 0x44816800, 0x0c0e7a7c, 0),
}


def apply(image):
    def check(addr, words):
        if struct.unpack_from('<%dI' % len(words), image, addr-BASE) != words:
            raise ValueError('Unexpected perspective setup at %#x' % addr)

    # Last five words of the bypassed PAL resizer, immediately after M1 drain.
    check(0x38c648, (0x10000017, 0x0260502d))
    check(STUB, (0x43001a, 0x1012, 0x30440001, 0x10000002, 0x823821))
    check(0x518db4, (0x3f4ccccd,))  # 512/640
    check(0x51ba4c, (0x3f733333,))  # original NTSC vertical scale
    for addr, tail in SITES.items():
        check(addr, HEADER + tail)

    # The zoom effect sets the viewport on every update, then resets it.
    for addr in (0x2dca64, 0x2dcd88):
        check(addr, (0x0c0e7a6e, 0x46007c06))
    check(0x51a410, (0x40de9bd3,))
    check(0x2dcd94, (0x28630083,))

    # Set height and center Y, tail-call the ordinary viewport setter.
    struct.pack_into('<5I', image, STUB-BASE, 0x3c0143e0, 0x44817000,
                     0x3c014360, 0x08000000 | (0x39e9b8 >> 2), 0x44818000)
    for addr, tail in SITES.items():
        struct.pack_into('<I', image, addr+24-BASE, 0x0c000000 | (STUB >> 2))
        # gp = 0x520b70. Keep the original aspect setter and return address.
        words = (0xc78c8244, 0xc78daedc) + (0,)*(len(tail)-4) + (0x0c0e7a7c, 0)
        struct.pack_into('<%dI' % len(words), image, addr+32-BASE, *words)

    for addr in (0x2dca64, 0x2dcd88):
        struct.pack_into('<I', image, addr-BASE, 0x0c000000 | (STUB >> 2))
    # Sole reference at 2dca2c. Match the 320-unit cap in 56 updates.
    struct.pack_into('<f', image, 0x51a410-BASE, 320/56)
    # PAL alone holds after reset for 14 more updates. 14*30/25 rounds to 17.
    struct.pack_into('<H', image, 0x2dcd94-BASE, 141+17)
