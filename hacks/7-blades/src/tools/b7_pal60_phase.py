"""Deliver whole ticks to the scheduled update, including at exact half speed.

In-game the manual pass ends in a clock call, then the scheduler runs and
calls the same clock again. Both passes run actors. Only the scheduler runs
the mission callback. Leave the double accumulator and pause logic intact.
"""
import struct

BASE = 0x1ff000

# Use the existing phase byte, originally only written, never read in SLES.
# At manual entry clear any stale marker. On return mark the single call
# that should accumulate time but defer delivery until the next manual pass.
# Clear it at every clock exit so standalone/menu calls keep their behavior.
BLOCKS = (
    (0x3b5430, (0xa382c998,), (0xa380c998,)),
    (0x3b5688, (0xa380c998, 0x03e00008, 0x27bd0060, 0),
     (0x24020001, 0xa382c998, 0x03e00008, 0x27bd0060)),
    (0x3a9580, (0x14400059,), (0x14400061,)),  # paused -> clear tick
    (0x3a96e8, (
        0x8f83c8ec, 0x8f82c8e8, 0x10620005, 0x2402fff7,
        0x36100004, 0x02028024, 0x10000003, 0xaf83c8e8,
        0x2402fffb, 0x02028024, 0xaf90c8fc, 0xdfbf0010,
        0xdfb00000, 0x03e00008, 0x27bd0020, 0,
    ), (
        0x9384c998,  # lbu a0, phase(gp)
        0x8f83c8e8,  # lw v1, delivered(gp), v0 still holds current
        0x0064100b,  # movn v0, v1, a0
        0x10430004,  # beq v0, v1, clear
        0x2403fff7,  # mask = ~8
        0xaf82c8e8,  # sw v0, delivered(gp)
        0x10000002,  # b apply_mask
        0x36100004,  # set tick
        0x2403fffb,  # clear: mask = ~4
        0x02038024,  # apply_mask: and s0, s0, v1
        0xaf90c8fc,  # sw s0, flags(gp)
        0xa380c998,  # sb zero, phase(gp)
        0xdfbf0010, 0xdfb00000, 0x03e00008, 0x27bd0020,
    )),
)

# PAL-specific branches and multiply/divide expressions compiled as shifts
# in Japan. Store only operand changes. Leave all PAL branch targets intact.
OPERANDS = (
    (0x20a078, 0x2403000d, 16),   # 6B tail quarter-turn divisor
    (0x2da07c, 0x24020014, 24),   # 68 PAL-only hold
    (0x2da0a0, 0x2a820024, 43),
    (0x2da0ac, 0x2a820024, 43),
    (0x2da0b8, 0x2a820024, 43),
    (0x2da0c4, 0x2a820024, 43),
    (0x2e2210, 0x2402000a, 8),    # 128 levels over 16 steps
    (0x2e2330, 0x2402000a, 8),
    (0x2e2588, 0x2402000a, 8),
    (0x2e25a4, 0x2403000a, 8),
    (0x2e268c, 0x2403000a, 8),
    (0x3b53b0, 0x28430032, 60),   # PAL-only soft reset hold
)

# Four frame-stepped particle coefficients unique to effect 68.
PARTICLES = (
    (0x51a398, 0x4ee5a8, 0x3cc49ba6, 0x3cb43958),
    (0x51a39c, 0x4ee5ac, 0x3fce147b, 0x3fb1eb85),
    (0x51a3a0, 0x4ee5b0, 0x3a54562e, 0x3a1fe868),
    (0x51a3a4, 0x4ee5b4, 0x3db22d0e, 0x3d89374c),
)


def verify_reference(reference):
    for _, source, _, expected in PARTICLES:
        if struct.unpack_from('<I', reference, source - BASE)[0] != expected:
            raise ValueError(f'Unexpected effect coefficient at {source:#x}')


def apply(image):
    edits = list(BLOCKS)
    edits.extend((a, (w,), ((w & 0xffff0000) | n,)) for a,w,n in OPERANDS)
    edits.extend((a, (w,), (v,)) for a,_,w,v in PARTICLES)
    for start, old, new in edits:
        if len(new) != len(old) or struct.unpack_from(f'<{len(old)}I', image, start-BASE) != old:
            raise ValueError(f'Unexpected second-pass data at {start:#x}')
    for start, _, new in edits:
        struct.pack_into(f'<{len(new)}I', image, start-BASE, *new)
