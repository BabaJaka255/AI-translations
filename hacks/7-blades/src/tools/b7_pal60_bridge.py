"""Retain European 1E bridge event times at 30 updates per second."""
import hashlib
import struct

BASE = 0x1ff000
ROUTINE_SHA256 = '949920dcd6503d36ed97bc07c9942d3bcd87bd4e00c5597e253021c3486dabaf'
RELEASES = (9, 17, 25, 34, 42, 50, 59, 67, 75, 84, 92, 100, 109)


def frames(n):
    """Nearest integer at 30 Hz for a signed count at 25 Hz."""
    return (n * 6 + 2) // 5


def apply(image):
    # Guard the whole event, physics and camera block, including branch slots.
    if hashlib.sha256(image[0x2fdb80-BASE:0x300648-BASE]).hexdigest() != ROUTINE_SHA256:
        raise ValueError('Unexpected European bridge routine')
    changes = {}

    def edit(pc, before, after):
        if pc in changes or struct.unpack_from('<I', image, pc-BASE)[0] != before:
            raise ValueError(f'Unexpected bridge instruction or data at {pc:#x}')
        changes[pc] = after

    def imm(pc, old, new):
        high = struct.unpack_from('<I', image, pc-BASE)[0] & 0xffff0000
        edit(pc, high | (old & 65535), high | (new & 65535))

    # The signed sequence starts one second before the first major break.
    # Preserve the dormant (-10000) and finished (-9999) markers.
    for pc, n in [(0x2fddf8, -25), (0x2fded0, 1000), (0x2fdee8, -1000)]:
        imm(pc, n, frames(n))

    # The six major events select debris groups 0..5 by dividing the counter
    # by one second. Preserve the inclusive bounds in both dispatch paths.
    for pc, n in [(0x2fdec8, 125), (0x2fdee0, 50), (0x2fdef4, 50),
                  (0x2fdf08, 50), (0x2fdf20, 100), (0x2fdf28, 25),
                  (0x2fdfc4, 75), (0x2fe054, 125), (0x2fe060, 25)]:
        imm(pc, n, frames(n))
    for pc, n in [(0x2fdf18, 50), (0x2fdfbc, 100)]:
        imm(pc, n+1, frames(n)+1)

    # Only positive release counts enter this path. The original signed
    # shift divides by eight. Divide by ten instead to keep the same IDs
    # for both the explosion positions and the deck countdown array.
    for i, n in enumerate(RELEASES, 1):
        if n // 8 != i or frames(n) // 10 != i:
            raise ValueError('Bridge release maps to the wrong section')
        imm(0x2fe710 + 12*(i-1), n, frames(n))
    edit(0x2fe7cc, 0x2403ffff, 0x2403000a)  # addiu v1,zero,10
    edit(0x2fe7dc, 0x0064182a, 0x0083001b)  # divu a0,v1
    edit(0x2fe7e0, 0x24820007, 0)
    edit(0x2fe7e4, 0x0083100b, 0x0000b012)  # mflo s6
    edit(0x2fe7ec, 0x0002b0c3, 0)

    # The 960-unit delay and the debris integrator already use 2*step.
    # These local effect and camera shake callers pass raw update counts.
    for pc, n in [(0x2fe5c8, 30), (0x2fe5d8, 20), (0x2feaac, 30),
                  (0x2feacc, 20), (0x2ffd10, 60), (0x2ffd18, 30),
                  (0x2ffd84, 30), (0x2ffd8c, 20)]:
        imm(pc, n, frames(n))

    # 83 is a camera mode sentinel. Only the return phase counts down.
    for pc in (0x2fdeb4, 0x2fdef8):
        imm(pc, 25, 30)
    imm(0x3003f0, 26, 31)

    # The camera blends (old*w + target)/(w+1). Match real-time decay
    # in both modes. Round w to what a single LUI can load, then derive
    # the reciprocal from that exact weight to preserve the fixed point.
    def bits(x):
        return struct.unpack('<I', struct.pack('<f', x))[0]

    for pc, address, weight in [(0x3003fc, 0x51a880, 4), (0x300410, 0x51a884, 9),
                                (0x300474, 0x51a888, 4), (0x3004a0, 0x51a88c, 9)]:
        decay = (weight / (weight+1)) ** (25/30)
        high = (bits(decay / (1-decay)) + 0x8000) >> 16
        actual = struct.unpack('<f', struct.pack('<I', high << 16))[0]
        imm(pc, bits(weight) >> 16, high)
        edit(address, bits(1/(weight+1)), bits(1/(actual+1)))

    for address, value in changes.items():
        struct.pack_into('<I', image, address-BASE, value)
