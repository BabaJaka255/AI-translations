"""Import the European Stage 2 environment mapping lists into a Japanese build."""
import argparse
from pathlib import Path
import shutil
import struct
import sys

import b7_lz as lz
import b7_peace as bp
import b7_remux as br

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'toolkit'))
from rhtk.ps2 import Iso

MOVIES = ('G2/G0230_2J', 'G2/G0241_2M', 'G2/G0250_2M', 'G2/G0280_2L',
          'G2/G0300_2M', 'Y2/Y0170_2L', 'Y2/Y0180_2M', 'Y2/Y1165_2M', 'Y2/Y1170_2M')


def config(payload):
    entries = bp.ncb_list(payload)
    (i, off, size), = [(i, o, s) for i, (n, o, s) in enumerate(entries) if n == 'config.txt']
    limit = min((o for _, o, _ in entries if o > off), default=len(payload))
    return i, off, limit, payload[off:off+size]


def transfer(movie, european, stage):
    data = br.extract(movie)
    index, off, limit, old = config(data)
    replacement = config(br.extract(european))[3]
    # The eight lines after the animated textures are 16-character names.
    # Only A/B/C/E receive gold highlights. PAL leaves D_OUGON alone.
    slots = [b'KATANA01']
    if stage == '2M':
        slots += [b'A_OUGON', b'B_OUGON', b'C_OUGON', b'E_OUGON']
    slots += [b'none'] * (8-len(slots))
    blank = b'none\n' * 8
    original = lz.decompress(old)
    expected = original.replace(blank, b'\n'.join(slots) + b'\n')
    if original.count(blank) != 1 or lz.decompress(replacement) != expected:
        raise ValueError('Unexpected configuration or unrelated PAL edits')
    end = off + len(replacement)
    if end > limit or any(data[off+len(old):end]):
        raise ValueError('Insufficient padding after config.txt')
    patched = bytearray(data)
    patched[off:end] = replacement
    struct.pack_into('<I', patched, 4 + index*32 + 28, len(replacement))
    result = br.remux(movie, patched)
    if br.extract(result) != patched or br.remux(result, b'') != br.remux(movie, b''):
        raise ValueError('Movie round trip failed')
    return result


def build(source, europe, output):
    with Iso(str(source)) as jp, Iso(str(europe)) as pal:
        jp.read_file('/SLPM_650.08')
        pal.read_file('/SLES_501.09')
        with output.open('xb') as out, source.open('rb') as src:
            shutil.copyfileobj(src, out, 8 << 20)
            for name in MOVIES:
                path = '/MOVIE/' + name + '.PSS'
                entry = jp.find(path)
                result = transfer(jp.read_file(entry), pal.read_file(path), name[-2:])
                out.seek(entry.lba * 2048)
                out.write(result)
                print(path, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('japanese_build', 'europe_iso', 'output'):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    build(args.japanese_build, args.europe_iso, args.output)
