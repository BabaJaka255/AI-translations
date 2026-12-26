"""Build a direct-boot European 7 Blades 1E test from two retail DVDs."""
import argparse
import hashlib
from pathlib import Path
import struct
import sys
import tempfile

import b7_remux as pss
import b7_pal60_feedback as feedback

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "toolkit"))
from rhtk.ps2 import Iso, patch_iso

MOVIE = "/MOVIE/G1/G0050_1E.PSS"
BOOT = "/SLES_501.09"
EU = "1919d69221124fd5e89a90481290b8b980547d56"
JP = "faa45d3fa1d382b6f78ad31463981382885f24c4"


def verify(path, expected):
    digest = hashlib.sha1()
    with path.open("rb") as src:
        for part in iter(lambda: src.read(2**20), b""):
            digest.update(part)
    if digest.hexdigest() != expected:
        raise ValueError(f"{path} needs SHA-1 {expected}, got {digest.hexdigest()}")


def media(movie):
    """Compare all non-data packs after masking only embedded data payloads."""
    for pack in pss.split_packs(movie):
        spans, only_data = pss.data_pes(pack)
        if not only_data:
            block = bytearray(pack)
            for start, size in spans:
                block[start:start + size] = bytes(size)
            yield block


def executable(original, stage=4):
    data = bytearray(original)

    def write(addr, value):
        struct.pack_into("<I", data, addr - 0x1ff000, value)

    for addr in (0x51bb28, 0x51bb2c, 0x51bb30):
        write(addr, 0x3f000000)  # two half-steps per update
    for addr, frames in [(0x300988, 60), (0x3009c8, 100), (0x300a04, 30),
                         (0x300a28, 30), (0x300a74, 64), (0x300ab8, 300),
                         (0x300b90, 900)]:
        write(addr, (0x24020000 if frames == 30 else 0x24040000) + frames)

    # NTSC GS modes 6 and 7. Keep the stage's 512-wide render target.
    # The overlay packet builds ZBUF_1 independently of the draw environment.
    # Check the entire instruction sequence including its GS register number.
    packet = (0x8f84becc, 0x24060001, 0x00063438, 0x34c60100,
              0x00063438, 0x34c60080, 0x0c0f092e, 0x2405004e)
    if struct.unpack_from('<8I', data, 0x2f2264 - 0x1ff000) != packet:
        raise ValueError("Unexpected European ZBUF_1 overlay packet")
    if struct.unpack_from('<10I', data, 0x49e3f8 - 0x1ff000) != (
            1, 3, 0, 512, 512, 0x3f800000, 2, 0, 64, 128):
        raise ValueError("Unexpected European gameplay buffer layout")
    for base, pages in [(0x49e3d0, 70), (0x49e3f8, 56)]:
        write(base + 4, 2)
        write(base + 16, 448)
        write(base + 32, pages)
        write(base + 36, pages * 2)
    # Use the same Z page as both 512x448 draw environments. The PAL value
    # of 128 reads 16 pages (64 Z24 rows) past the cleared area at the bottom.
    z_page, = struct.unpack_from('<I', data, 0x49e41c - 0x1ff000)
    write(0x2f2278, 0x34c60000 | z_page)
    write(0x2f25f4, 0x24060200)  # cancel 512/448 vertical stretch

    write(0x2f263c, 0x24427200)  # sprite origin for 448 active lines
    feedback.apply(data)

    # Movie GS setup and bypass PAL resizer (branch to 0x38c6a8).
    for addr, op in [(0x38cc90, 0x24060002), (0x38cca8, 0x24070280),
                     (0x38ccb0, 0x240801c0), (0x38ccc4, 0x24060280),
                     (0x38ccc8, 0x240700e0), (0x38c648, 0x10000017),
                     (0x38c64c, 0x0260502d)]:
        write(addr, op)

    # Original 30-frame cues. Center and position text in the lower bar.
    for addr in (0x51a6d0, 0x51a6d4):
        write(addr, 0x3f800000)
    for addr, op in [(0x2f3c1c, 0x24130140), (0x2f3b3c, 0x241600c0),
                     (0x2f3cf0, 0x240500cd), (0x2f3d04, 0x241600c6),
                     (0x2ef228, 0x24426c00), (0x2ef230, 0x24e76c00),
                     (0x2ef204, 0x25297900), (0x2ef20c, 0x25087900),
                     (0x2f3b2c, 0x2404000e), (0x2f3b34, 0x2405000e)]:
        write(addr, op)

    if stage is not None:
        select_stage(data, stage)
    return data


TEST_STAGES = (4, 5, 6, 7, 8, 16, 27, 33, 35, 36, 53, 57, 80, 84, 87, 88)


def select_stage(image, stage):
    """Redirect after normal startup, including the game's subtitle font upload."""
    if stage not in TEST_STAGES:
        raise ValueError("Unsupported direct stage selection")
    site = 0x3b3e4c
    offset = site - 0x1ff000
    if struct.unpack_from("<II", image, offset) != (0x100000c7, 0x240503e9):
        raise ValueError("Unexpected European startup sequence")
    # State 1010 has finished the system and memory card checks. Re-enter
    # the dispatcher with a0 = stage in the delay slot, before the logos.
    # Jumping straight into gameplay here skips stage and movie loading.
    delta = (0x3b3e00 - (site + 4)) // 4
    struct.pack_into("<II", image, offset, 0x10000000 | (delta & 0xffff),
                     0x24040000 | stage)


def build(europe, japan, output):
    if output.exists():
        raise FileExistsError(output)
    print("Checking both retail images...", flush=True)
    verify(europe, EU)
    verify(japan, JP)
    with Iso(str(europe)) as eu, Iso(str(japan)) as jp:
        level = pss.extract(eu.read_file(MOVIE))
        source = jp.read_file(MOVIE)
        boot = executable(eu.read_file(BOOT))
    movie = pss.remux(source, level)
    payload = pss.extract(movie)
    if not payload.startswith(level) or any(payload[len(level):]):
        raise ValueError("European archive verification failed")
    if list(media(source)) != list(media(movie)):
        raise ValueError("Japanese media verification failed")

    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        elf, stream = Path(folder) / "boot", Path(folder) / "movie"
        elf.write_bytes(boot)
        stream.write_bytes(movie)
        with output.open("xb"):
            pass
        try:
            patch_iso(str(europe), str(output), {BOOT: str(elf), MOVIE: str(stream)})
            # The streaming reader fetches beyond the last sector of the file.
            with output.open("r+b") as out:
                sectors = out.seek(0, 2) // 2048 + 256
                out.truncate(sectors * 2048)
                out.seek(16 * 2048 + 80)
                out.write(struct.pack("<I", sectors) + struct.pack(">I", sectors))
            with Iso(str(output)) as check:
                if check.read_file(MOVIE) != movie or check.read_file(BOOT) != boot:
                    raise ValueError("ISO readback failed")
        except BaseException:
            output.unlink()
            raise
    print(f"Verified {len(level)} European data bytes and Japanese media.")
    print(f"Stage 1E test image ready at {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("europe", "japan", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        build(args.europe, args.japan, args.output)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
