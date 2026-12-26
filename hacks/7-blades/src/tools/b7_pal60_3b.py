"""Preserve the PAL 3B repeating vibration without changing script counters."""
import hashlib
import struct

BASE = 0x1ff000
BLOCKS = (
    (0x348a78, 0x348aa8, 'dbdb07a8ba43ccbdb2f8e3fcfddc63ce5411f8bb263447f68ffa4804135326e1'),
    (0x348bb4, 0x348bf8, '28621bc8b445c9bb6eca2e49eab323f48cba64e7c3bc4eb167a819bec371b8a7'),
)


def apply(image):
    for start, end, digest in BLOCKS:
        if hashlib.sha256(image[start-BASE:end-BASE]).hexdigest() != digest:
            raise ValueError('Unexpected 3B vibration code')
    # Both state 0 and state 3 request a pulse every six PAL updates.
    # Share a leaf routine inside the two existing slots. The surrounding
    # function already saves ra. Keep the state 3 increment in the delay slot.
    call = 0x0c000000 | (0x348bcc >> 2)
    first = (
        call, 0, 0x10000008, 0,  # return to 0x348aa8
        0x14400003, 0x24050020,  # dispatch if v0 != 0, strength 32
        0x03e00008, 0,
        0x0000302d, 0x080e9536, 0x24070006,  # tail call, 6/60 = 5/50
    )
    second = (
        0x8f83c2c4, 0x24650001, call, 0xaf85c2c4,
        0x1000000b, 0x8f82c298,  # return to 0x348bf4 and reload target
        # Test (5 * count + 2) % 36 < 5 for the nearest logic tick.
        0x00051080, 0x00451021, 0x24420002, 0x24030024,
        0x0043001b, 0x00001010, 0x2c420005,
        0x10000000 | (((0x348a8c - 0x348bec)//4) & 0xffff),
        0x8f84c9f4, 0,
    )
    struct.pack_into('<11I', image, 0x348a7c-BASE, *first)
    struct.pack_into('<16I', image, 0x348bb4-BASE, *second)
