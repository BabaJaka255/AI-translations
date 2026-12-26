"""Y0070 is separate. Restore PAL pacing of G0070_2A at 30 updates/s."""
import hashlib
import struct

BASE = 0x1ff000
BLOCK = slice(0x3030e0 - BASE, 0x304000 - BASE)
EXPECTED = '5280fbe3511eccd7e00b9ed840214420c04e46d025b7aa0cc464613e5829e577'


def _schedule():
    # Reuse the original 40 words. Replace the old float conversion of the
    # random delay (900 + 5/6 * (rand % 3600)) with 1080 + rand % 3600.
    # Keep the same RNG call, storage, radius test, and projectile code.
    def branch(op, i, target):
        return op | ((target - i - 1) & 0xffff)

    # The projectile loop forms s7 from v0 at 0x303a10. The long wait
    # branch uses its delay slot to shift v1, leaving the countdown in v0.
    # It must land on LUI v0,0x54. The short wait executes that LUI in
    # its own delay slot and can enter the loop one instruction later.
    load_base = (0x303a04 - 0x3038a0) // 4
    skip = load_base + 1
    return [
        0x0c0f569a, 0, 0x24030e10, 0x0043001a, 0, 0, 0x00001010,
        0x24420438, 0xa782ce78,
        # 9. Above 100 units, increment the separation timer.
        0x3c0142c8, 0x44810000, 0x4600b036, 0,
        branch(0x45000000, 13, 21), 0x8782ce78,
        # Near the player, clear the timer and cap the countdown at 199.
        0x284300c8, branch(0x14600000, 16, 24), 0xaf80ce80,
        0x240200c7, branch(0x10000000, 19, 24), 0xa782ce78,
        0x8f82ce80, 0x24420001, 0xaf82ce80,
        # 24. Only the last 199 updates are eligible for a drop.
        0x8782ce78, 0x284300c8, branch(0x10600000, 26, load_base), 0x00021880,
        # (5*remaining + 2) % 48 < 5 selects the nearest 30 Hz update
        # to each multiple of eight PAL updates. No cumulative rounding.
        0x00621021, 0x24420002, 0x24030030, 0x0043001b,
        0, 0, 0x00001010, 0x2c420005, branch(0x10400000, 36, skip),
        0x3c020054, 0, 0,
    ]


def apply(image):
    if hashlib.sha256(image[BLOCK]).hexdigest() != EXPECTED:
        raise ValueError('Unexpected 2A camera or aircraft routine')
    edits = {
        # Two camera ticks per update. Keep the secondary comparison in sync.
        0x303130: (0x2404014c, 0x2404018e),
        0x2e7314: (0x2403014b, 0x2403018d),
        # Reuse the private random-delay float for the camera's 0.5 * 5/6.
        0x51a93c: (0x3f555555, 0x3ed55555),
        0x3031b4: (0x3c013f00, 0xc7869dcc),
        0x3031b8: (0x44813000, 0),
        0x3031e0: (0x3c014120, 0x3c014140),
        # Keep the first positional cue immediate and the repeats one second apart.
        0x304f18: (0x24020018, 0x2402001d),
        0x3033cc: (0x28420019, 0x2842001e),
        0x3034f4: (0x284202ef, 0x28420385),
        0x304f14: (0x240300a6, 0x240300c7),
        0x303898: (0x1c600012, 0x1c60000a),
    }
    for a, (old, _) in edits.items():
        if struct.unpack_from('<I', image, a - BASE)[0] != old:
            raise ValueError(f'Unexpected 2A value at {a:#x}')
    struct.pack_into('<40I', image, 0x3038a0 - BASE, *_schedule())
    for a, (_, new) in edits.items():
        struct.pack_into('<I', image, a - BASE, new)
