"""Preserve the European Y1070_2U sky blend rates at 60 Hz."""
import hashlib
import struct

BASE = 0x1ff000
ROUTINE = slice(0x33c300 - BASE, 0x33c380 - BASE)
EXPECTED = 'ee95bd5e6095e0bdfdfce8d2171ddb0df6ed99d1e9c245d823d3a061e163bb98'
RATES = slice(0x51b4a4 - BASE, 0x51b4ac - BASE)


def apply(image):
    # Two half-steps per logic update. Keep both modes and the original clamp.
    if hashlib.sha256(image[ROUTINE]).hexdigest() != EXPECTED:
        raise ValueError('Unexpected 2U sky routine')
    if image[RATES] != struct.pack('<ff', 1/9000, 1/4500):
        raise ValueError('Unexpected 2U sky increments')
    image[RATES] = struct.pack('<ff', 1/10800, 1/5400)
