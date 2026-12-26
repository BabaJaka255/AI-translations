"""Generate a local PCSX2 ELF override from a 7 Blades European 60 Hz disc."""
import argparse
from pathlib import Path
import struct

import b7_pal60 as base


def build(disc, output, stage):
    with base.Iso(str(disc)) as game:
        image = bytearray(game.read_file(base.BOOT))
    # Require the converted movie path, original dispatcher and normal DMA reset.
    for address, expected in ((0x38c648, 0x10000017), (0x3b3d9c, 0x240403f2),
                              (0x38cc78, 0x0c0ef834), (0x38cc90, 0x24060002)):
        if struct.unpack_from("<I", image, address - 0x1ff000)[0] != expected:
            raise ValueError("Use a normal-boot European 60 Hz build")
    base.select_stage(image, stage)
    with output.open("xb") as f:
        f.write(image)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("disc", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--stage", type=int, choices=base.TEST_STAGES, default=6,
                        help="Use 5 for the Sky Ninja fight, 6 for 2T or 84 for 2I")
    args = parser.parse_args()
    build(args.disc, args.output, args.stage)
