"""Review the full conversion's control transfers and R5900 delay slots."""
import struct
import sys

from b7_pal60 import BOOT, Iso
from b7_pal60_disc import boot_image


BASE = 0x1ff000
END = 0x3e92fc
RETURN = -1

# Expected target and delay instruction. A JR returns to the caller.
# Keep this table independent of the patch encoders.
REVIEWED = {
    # Perspective calls retain the original argument moves. The stub sets
    # the corrected Y center and tail-calls the original viewport setter.
    **{pc: (0x38c694, 0x46007c06)
       for pc in (0x224858, 0x2dca64, 0x2dcd88, 0x2ef988, 0x3b5ac4)},
    0x38c6a0: (0x39e9b8, 0x44818000),

    # The particle paths load the caller's local flag and keep both loads
    # needed at the ground and wind continuations.
    0x2e19c8: (0x3e92b0, 0xafa000e4),
    0x2e1f08: (0x3e92e4, 0x8fa400fc),
    0x3e92b4: (0x3e92dc, 0x24450002),
    0x3e92dc: (0x2e1f78, 0xafa400fc),
    0x3e92e4: (0x3e92f4, 0xc4410008),
    0x3e92ec: (0x2e1f10, 0x3c014296),
    0x3e92f4: (0x2e1f34, 0),

    # Select the free subtitle packet, with the first pointer in s0.
    0x2f3dd0: (0x2f3de0, 0x00a0802d),
    # FlushCache(0) returns to the publication store in RC6.
    0x2f3ecc: (0x3dfde0, 0x0000202d),

    # Street 1. The long wait must enter at the LUI. The short wait
    # executes the same LUI in its own delay slot.
    0x303898: (0x3038c4, 0xa782ce78),
    0x3038d4: (0x3038f4, 0x8782ce78),
    0x3038e0: (0x303900, 0xaf80ce80),
    0x3038ec: (0x303900, 0xa782ce78),
    0x303908: (0x303a04, 0x00021880),
    0x303930: (0x303a08, 0x3c020054),

    # 3B vibration. Load the controller owner for the shared dispatch,
    # keep the original counter store and reload the state 3 target.
    0x348a7c: (0x348bcc, 0),
    0x348a84: (0x348aa8, 0),
    0x348a8c: (0x348a9c, 0x24050020),
    0x348a94: (RETURN, 0),
    0x348aa0: (0x3a54d8, 0x24070006),
    0x348bbc: (0x348bcc, 0xaf85c2c4),
    0x348bc4: (0x348bf4, 0x8f82c298),
    0x348be8: (0x348a8c, 0x8f84c9f4),

    # Bypass the resizer. Its old storage holds the M1 drain check and
    # the perspective stub, which have separate callers.
    0x38c648: (0x38c6a8, 0x0260502d),
    0x38c650: (0x38cff8, 0x8ea30004),
    0x38c660: (0x38cfd0, 0x8f89c7e8),
    0x38c66c: (0x38cfd0, 0),
    0x38c684: (0x38cfd0, 0),
    0x38c68c: (0x38cff8, 0),
    0x38cff0: (0x38c650, 0),

    # Pause and no-tick paths set up the clear mask before applying it.
    # Both epilogues restore the stack in the return delay slot.
    0x3a9580: (0x3a9708, 0xffbf0010),
    0x3a96f4: (0x3a9708, 0x2403fff7),
    0x3a9700: (0x3a970c, 0x36100004),
    0x3a9720: (RETURN, 0x27bd0020),
    0x3b5690: (RETURN, 0x27bd0060),
}


def target(pc, word):
    op = word >> 26
    if op in (2, 3):
        return (word & 0x3ffffff) << 2
    if (op in (1, 4, 5, 6, 7, 20, 21, 22, 23)
            or op in (16, 17, 18) and (word >> 21) & 31 == 8):
        return pc + 4 + 4 * (((word & 65535) ^ 0x8000) - 0x8000)
    if op == 0 and word & 63 in (8, 9):
        return RETURN
    return None


def check(original, patched):
    def read(pc, data=patched):
        return struct.unpack_from('<I', data, pc - BASE)[0]

    seen, slots = {}, {}
    sections = ((0x30389c, 0x303940), (0x3e92b0, END),
                (0x348a7c, 0x348aa8), (0x348bb4, 0x348bf4),
                (0x38c650, 0x38c6a8), (0x3a96e8, 0x3a9728),
                (0x3b5688, 0x3b5698), (0x2da14c, 0x2da18c),
                (0x2e2470, 0x2e24c4))
    for pc in range(0x200000, END, 4):
        new = read(pc)
        dest = target(pc, new)
        if new != read(pc, original):
            if dest is not None:
                assert dest != RETURN or new == 0x03e00008
                assert target(pc + 4, read(pc + 4)) is None
                seen[pc] = (dest, read(pc + 4))
            if (read(pc - 4) == read(pc - 4, original)
                    and target(pc - 4, read(pc - 4)) is not None):
                slots[pc] = new
        if dest is None or dest == RETURN or pc in REVIEWED:
            continue
        for start, end in sections:
            if start <= dest < end and not start <= pc < end:
                assert (pc, dest) in {
                    (0x2e245c, 0x2e2474), (0x2e246c, 0x2e2480),
                    (0x348964, 0x348a7c), (0x348a0c, 0x348a7c),
                }, (hex(pc), hex(dest))
    assert seen == REVIEWED
    assert read(0x2f3ed4) == 0xaf90d194
    # The other 56 slot edits only change immediate values.
    assert len(slots) == 60
    assert {p: v for p, v in slots.items() if v >> 16 != read(p, original) >> 16} == {
        0x2e2470: 0x240306ff,  # first rectangle path sets v1
        0x2ef99c: 0,           # use the aspect already loaded in f13
        0x38cfcc: 0x40124800,  # take the M1 counter snapshot
        0x3b5430: 0xa380c998,  # clear phase on entry
    }
    assert read(0x2e247c) == slots[0x2e2470]
    assert read(0x303a04) == read(0x303934)
    print(len(seen), 'control transfers and', len(slots), 'other delay slot edits passed')


if __name__ == '__main__':
    with Iso(sys.argv[1]) as iso:
        source = iso.read_file(BOOT)
    check(source, boot_image(source))
