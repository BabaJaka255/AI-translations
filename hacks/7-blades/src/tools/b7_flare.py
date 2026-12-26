"""Add experimental sunlight to the English Japanese ISO with Yuri's sight."""
import argparse
from pathlib import Path
import shutil
import sys

import b7_lz as lz
import b7_peace as bp
import b7_remux as br
from b7_build_jp import CC, CF_FX
from b7_sight import extend

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'toolkit'))
from rhtk.ps2 import Iso

MOVIES = ('G1/G0010_1A', 'G1/G1000_TG', 'G2/G0170_2V', 'G2/G0230_2J',
          'G2/G1160_2V', 'Y1/Y0010_1A', 'Y1/Y1000_TY', 'Y2/Y1110_2V')
TEXTURES = {'lens4.rh2', 'lens_a.rh2', 'lens_b.rh2', 'lens_c.rh2', 'lens_d.rh2'}


def install(elf, cc=CC):
    jal = 0x0c000000
    hooks = [(0x2f544c, jal | (0x2f1600 >> 2), jal, 'flare_load'),
             (0x2f1f90, 0x03e00008, 0x08000000, 'flare_draw'),
             (0x389098, jal | (0x3bc2c8 >> 2), jal, 'flare_sync')]
    return extend(elf, cc, 'flare', 'flare_draw', hooks, CF_FX)


def unpack(data):
    return {n: data[o:o+s] for n, o, s in bp.ncb_list(data)}


def effects(original, pal):
    members = bp.r_unpack(original)
    extra = [(n, size, bp.tighten(raw)) for n, size, raw in bp.r_unpack(pal) if n in TEXTURES]
    if {n for n, _, _ in extra} != TEXTURES or any(n in TEXTURES for n, _, _ in members):
        raise ValueError('Unexpected effect texture set')
    source = {n: bp.member_dec(raw) for n, _, raw in bp.r_unpack(pal) if n in TEXTURES}
    if any(bp.member_dec(raw) != source[n] for n, _, raw in extra):
        raise ValueError('Texture recompression failed')
    result = bp.r_pack(members + extra)
    if bp.r_unpack(result) != members + extra:
        raise ValueError('Effect archive failed round trip')
    return result


def repack(movie, original, replacement, cache):
    data = br.extract(movie)
    parts = unpack(data)
    if parts['effect.r'] != original:
        raise ValueError('Unexpected stage effects')
    parts['effect.r'] = replacement
    header = bp.ncb_list(data)[0][1]
    out = bp.ncb_build(parts.items(), header)
    for name in ('yuri.rh0', 'gokurakumaru.rh0', 'touryou.rh0', 'togizou.rh0'):
        if len(out) <= len(data):
            break
        if name not in parts:
            continue
        raw = parts[name]
        if raw not in cache:
            decoded = lz.decompress(raw)
            packed = lz.compress(decoded)
            if lz.decompress(packed) != decoded:
                raise ValueError(f'Failed to recompress {name}')
            cache[raw] = packed
        parts[name] = cache[raw]
        out = bp.ncb_build(parts.items(), header)
    if len(out) > len(data):
        raise ValueError('Stage data would extend movie')
    result = br.remux(movie, out)
    if len(result) != len(movie) or unpack(br.extract(result)) != parts:
        raise ValueError('Movie failed round trip')
    return result


def write_exe(f, entry, data):
    # The sight build appends the executable at EOF. Only extend this layout.
    f.seek(0, 2)
    if f.tell() != ((entry.size + 2047) // 2048 + entry.lba) * 2048:
        raise ValueError('Executable must be last on disc')
    f.seek(entry.lba * 2048)
    f.write(data)
    f.write(bytes(-len(data) % 2048))
    sectors = f.tell() // 2048
    for pos, n in [(entry.rec_pos + 10, len(data)), (16 * 2048 + 80, sectors)]:
        f.seek(pos)
        f.write(n.to_bytes(4, 'little') + n.to_bytes(4, 'big'))


def build(source, europe, dest, cc=CC):
    with Iso(str(source)) as iso, Iso(str(europe)) as pal:
        exe = iso.find('/SLPM_650.08')
        code = install(iso.read_file(exe), cc)
        original = unpack(iso.read_file('/EFF/PEACE.NCB'))['effect.r']
        replacement = effects(original, unpack(pal.read_file('/EFF/PEACE.NCB'))['effect.r'])
        cache = {}
        with dest.open('xb') as f, source.open('rb') as src:
            shutil.copyfileobj(src, f, 8 << 20)
            write_exe(f, exe, code)
            for name in MOVIES:
                entry = iso.find('/MOVIE/' + name + '.PSS')
                movie = repack(iso.read_file(entry), original, replacement, cache)
                f.seek(entry.lba * 2048)
                f.write(movie)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sight_iso', type=Path)
    parser.add_argument('pal_iso', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--prefix', default=CC)
    args = parser.parse_args()
    build(args.sight_iso, args.pal_iso, args.output, args.prefix)
