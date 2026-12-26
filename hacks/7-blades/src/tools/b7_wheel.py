"""Add the PAL Stage 1A waterwheel to the Japanese English flare test ISO."""
import argparse
from pathlib import Path
import shutil
import struct

import b7_lz as lz
import b7_peace as bp
import b7_remux as br
from b7_build_jp import CC, CF
from b7_flare import Iso, unpack, write_exe
from b7_sight import extend

ASSET = 'STAGE1A_SUISYA.rh0'
MOVIES = ('G1/G0010_1A', 'G1/G0260_1C', 'G1/G1000_TG', 'Y1/Y0010_1A', 'Y1/Y1000_TY')


def install(elf, cc=CC):
    # The tutorial duplicates the loader and tick. Its original tick tail and
    # the loader's register restores are identical to the main stage versions.
    for left, right, size in ((0x2348d0, 0x2fbca0, 0xe4), (0x234f7c, 0x2fc534, 20)):
        a, b = left - 0x1ff000, right - 0x1ff000
        if elf[a:a+size] != elf[b:b+size]:
            raise ValueError('Unexpected tutorial code')
    hooks = [(0x234f74, 0x0c000000 | (0x23e9d0 >> 2), 0x0c000000, 'wheel_load'),
             (0x2333d8, 0x08000000 | (0x2348d0 >> 2), 0x08000000, 'wheel_tick'),
             (0x2fc52c, 0x0c000000 | (0x23e9d0 >> 2), 0x0c000000, 'wheel_load'),
             (0x2fa3b4, 0x08000000 | (0x2fbca0 >> 2), 0x08000000, 'wheel_tick')]
    data = extend(elf, cc, 'wheel.S', 'wheel_load', hooks, CF)
    # PAL 0x43f680 and 0x2f8894 move the adjacent building and widen its bounds.
    for addr, fmt, old, new in [(0x3fb2c8, '<f', 70.0, 80.0),
                                (0x234f2c, '<I', 0x24030019, 0x24030023),
                                (0x4348b8, '<f', 70.0, 80.0),
                                (0x2fc4e4, '<I', 0x24030019, 0x24030023)]:
        pos = addr - 0x1ff000
        if struct.unpack_from(fmt, data, pos)[0] != old:
            raise ValueError(f'Unexpected building data at {addr:#x}')
        struct.pack_into(fmt, data, pos, new)
    return data


def repack(movie, pal, cache):
    payload = br.extract(movie)
    parts = unpack(payload)
    header = bp.ncb_list(payload)[0][1]
    if ASSET in parts or 'TEX0201_C.rh2' not in parts or len(parts)*32 + 36 > header:
        raise ValueError('Unexpected Stage 1A archive')
    for name in (ASSET, 'STAGE1A_BENJO.rh0', 'STAGE1A_1E.rh0'):
        parts[name] = pal[name]
    # Both maps use three 80 x 30 layers. Only transfer the four cells
    # at the mill on each layer. Stage 1C also has unrelated changes.
    grid = 'STAGE1A.JLE' if 'STAGE1A.JLE' in parts else 'STAGE1C.JLE'
    local = bytearray(lz.decompress(parts[grid]))
    remote = lz.decompress(pal[grid])
    if len(local) != 57632 or local[:32] != remote[:32]:
        raise ValueError('Unexpected map grid')
    for layer in range(3):
        for row in (6, 7):
            start = 32 + 8 * ((layer * 30 + row) * 80 + 47)
            local[start:start+16] = remote[start:start+16]
    parts[grid] = lz.compress(bytes(local))
    if lz.decompress(parts[grid]) != local:
        raise ValueError('Grid failed round trip')
    out = bp.ncb_build(parts.items(), header)
    preferred = ('static1.grp', 'static2.grp', 'stage1a.grp', 'touryou.rh0',
                 'togizou.rh0', 'jihachi.rh0', 'shima.rh0', 'daruma.rh0', 'zeshiki.rh0',
                 'yuri_shadow.rh0', 'yuri.grp', 'yuri2.grp', 'yuri_s.grp', ASSET,
                 'SKY_V02B.rh2', 'touryou_shadow.rh0', 'togizou_shadow.rh0',
                 'jihachi_shadow.rh0', 'shima_shadow.rh0', 'daruma_shadow.rh0',
                 'touryou.grp', 'togizou.grp', 'jihachi.grp', 'shima.grp', 'daruma.grp')
    for name in (*preferred, *(n for n in parts if n not in preferred)):
        if len(out) <= len(payload):
            break
        raw = parts.get(name)
        if not raw or not raw.startswith(b'1.\\.'):
            continue
        if raw not in cache:
            decoded = lz.decompress(raw)
            packed = lz.compress(decoded)
            if lz.decompress(packed) != decoded:
                raise ValueError(f'Recompression failed for {name}')
            cache[raw] = min((packed, raw), key=len)
        parts[name] = cache[raw]
        out = bp.ncb_build(parts.items(), header)
    if len(out) > len(payload):
        raise ValueError(f'Stage exceeds available space by {len(out)-len(payload)}')
    result = br.remux(movie, out)
    if unpack(br.extract(result)) != parts or br.remux(movie, b'') != br.remux(result, b''):
        raise ValueError('Movie failed round trip')
    return result


def stages(source, europe, out):
    cache = {}
    for name in MOVIES:
        path = '/MOVIE/' + name + '.PSS'
        entry = source.find(path)
        pal = unpack(br.extract(europe.read_file(path)))
        print(path, flush=True)
        result = repack(source.read_file(entry), pal, cache)
        out.seek(entry.lba * 2048)
        out.write(result)


def build(source, europe, dest, cc=CC):
    with Iso(str(source)) as iso, Iso(str(europe)) as pal:
        entry = iso.find('/SLPM_650.08')
        code = install(iso.read_file(entry), cc)
        with dest.open('xb') as out, source.open('rb') as src:
            shutil.copyfileobj(src, out, 8 << 20)
            stages(iso, pal, out)
            write_exe(out, entry, code)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('flare_iso', type=Path)
    parser.add_argument('pal_iso', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--prefix', default=CC)
    args = parser.parse_args()
    build(args.flare_iso, args.pal_iso, args.output, args.prefix)
