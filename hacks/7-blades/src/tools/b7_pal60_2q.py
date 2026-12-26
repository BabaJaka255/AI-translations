"""Preserve PAL active time in Yuri's Y0070_2Q stage callback."""
import hashlib
import struct

BASE = 0x1ff000
CALLBACK = slice(0x3341b8 - BASE, 0x334498 - BASE)
EXPECTED = '0c079ca2efa0d722a7750439a2a365f65393b6b5ee41633300f5d1811af04bac'


def apply(image):
    # The 50-spawn condition and timeout are alternatives. Keep their ratio.
    # Other 30s nearby are actor IDs. The shared exit routine is unchanged.
    if hashlib.sha256(image[CALLBACK]).hexdigest() != EXPECTED:
        raise ValueError('Unexpected European 2Q callback')
    struct.pack_into('<H', image, 0x334280 - BASE, 36)    # 1.2 s per spawn
    struct.pack_into('<H', image, 0x334418 - BASE, 1800)  # 60 s of active play
