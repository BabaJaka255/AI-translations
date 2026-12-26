"""Restore 2V directional cue cooldowns for both routes at 30 logic updates/s."""
import hashlib
import struct

BASE = 0x1ff000
# Each range includes the counter increment, positional checks, call and reset.
GATES = (
    (0x34001c, 0x3400cc, 0x3400e4,
     '90f01aad2faef089ea5157858e1ecab084fdd4f54201177c7a360a9f7706c995'),
    (0x3402f8, 0x3403a4, 0x3403bc,
     'f0be150bd05fa3670a7e6274e5271d4e6c274a4831ddd41573a037c4bdcb00ef'),
)


def apply(image):
    for start, check, end, expected in GATES:
        if hashlib.sha256(image[start-BASE:end-BASE]).hexdigest() != expected:
            raise ValueError(f'Unexpected 2V cue routine at {start:#x}')
    # Raise both the saturation limit and the minimum age from 90 to 108.
    for start, check, _, _ in GATES:
        for address in (start + 4, check):
            struct.pack_into('<H', image, address - BASE, 108)
