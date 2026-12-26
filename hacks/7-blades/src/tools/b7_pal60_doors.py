"""Synchronize 2H and 2I doors with the existing 21-step player crossing."""
import hashlib
import struct

BASE = 0x1ff000
BLOCKS = (
    (0x316228, 0x316658, 'e622a2ad51516f5faf91214a333baaa080fff7f6fce0b017715b87c418d470a0'),
    (0x31e698, 0x31ee40, 'b6a2599b751ed49c6d88023d2e912b3e0c9bb5d0d4dea1bf08cb3df6670fbd6e'),
)

# Keep the opening and sound at count 12. Follow the Japanese close at
# counts 12..19, with an exact quarter turn and no overshoot on count 20.
EDITS = (
    ((0x3162a0, 0x3162bc, 0x31e704, 0x31e710, 0x31e72c, 0x31e778), 17, 20),
    ((0x3162c8,), 3276, 2048),
    ((0x31e738, 0x31e7c8, 0x31e84c), 2730, 2048),
    ((0x3162d8, 0x31e748, 0x31e7d8, 0x31e85c), 16380, 16384),
    ((0x31e6fc, 0x31e7b8, 0x31e83c), 11, 12),
    ((0x31e74c, 0x31e7e0, 0x31e864), -10, -11),
    ((0x31630c,), 19, 21),  # keep the 2H object active through closure
    ((0x31660c, 0x31edd4), 16, 19),  # last-step fallback on early release
)


def apply(image):
    for start, end, digest in BLOCKS:
        if hashlib.sha256(image[start-BASE:end-BASE]).hexdigest() != digest:
            raise ValueError(f'Unexpected door routine at {start:#x}')
    for addresses, old, new in EDITS:
        for addr in addresses:
            if struct.unpack_from('<h', image, addr-BASE)[0] != old:
                raise ValueError(f'Unexpected door operand at {addr:#x}')
    for addresses, old, new in EDITS:
        for addr in addresses:
            struct.pack_into('<h', image, addr-BASE, new)
