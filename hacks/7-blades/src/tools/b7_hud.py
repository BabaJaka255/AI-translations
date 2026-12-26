"""Localize the two weapon atlases and tune the tutorial text in the wheel test ISO."""
import argparse
import hashlib
from pathlib import Path
import shutil
import struct

import numpy as np
from PIL import Image
import b7_lz as lz
import b7_peace as bp
import b7_remux as br
from b7_strings import fw
import b7_rh2edit as rh
from b7_flare import Iso

# Row-major order in the two 256x256 atlases. PAL uses the same Japanese
# artwork. The names come from its English table at 0x497424, with spacing
# normalized and a shortened name for the hidden cannon.
NAMES = {
    'g_iten.rh2': ('First Blade', 'Second Blade', 'Third Blade', 'Fourth Blade',
                   'Fifth Blade', 'Sixth Blade', 'Seventh Blade', 'Fang of Dragon',
                   'Broken Sword'),
    'y_iten.rh2': ('Kittycat', 'Pistol 2', 'Pistol 3', 'Pistol 4', 'Rifle',
                   'Gatling Gun', 'Shotgun', 'Launcher', 'Gunpowder Ball', '7-Branch Cannon'),
}


def atlas(data, names, font):
    idx, palette = rh.get(data)
    idx = idx.copy()
    glyphs, colors = rh.get(font)
    gray = np.where((palette[:, 3] == 255) & (np.ptp(palette[:, :3], axis=1) == 0))[0]

    def ink(v):
        return gray[np.argmin(abs(palette[gray, 0] - v))]

    def label(text, x, y, width, height, max_height):
        tile = idx[y:y+height, x:x+width]
        tile[:] = 0
        letters = []
        for c in text:
            if c == ' ':
                letters.append(np.zeros((16, 4), np.uint8))
                continue
            row, col = divmod(ord(c)-32, 16)
            bits = glyphs[16*row:16*row+16, 16*col:16*col+16]
            a = colors[bits, 0].astype(np.uint8)
            a[colors[bits, 3] == 0] = 0
            used = np.where(a.max(axis=0) >= 48)[0]
            letters.extend([a[:, used[0]:used[-1]+1], np.zeros((16, 1), np.uint8)])
        line = np.hstack(letters)
        rows = np.where(line.max(axis=1) >= 48)[0]
        line = line[rows[0]:rows[-1]+1, :]
        h = min(max_height, round(line.shape[0]*1.6))
        w = min(width-6, 92, round(line.shape[1]*h/line.shape[0]))
        a = np.asarray(Image.fromarray(line).resize((w, h), Image.Resampling.LANCZOS))
        left, top = (min(width, 100)-w-1)//2, (height-h-1)//2
        yy, xx = np.where(a >= 48)
        for dy, dx in ((0, 1), (1, 0), (1, 1), (2, 1), (1, 2)):
            tile[yy+top+dy, xx+left+dx] = ink(8)
        for level in range(48, 256, 32):
            tile[top:top+h, left:left+w][a >= level] = ink(min(248, level+30))

    for i, text in enumerate(names):
        label(text, i%2*104, i//2*32, 104, 32, 18)
    if len(names) == 9:
        label('Fan', 208, 120, 24, 24, 11)
        x, y = 208, 144
    else:
        x, y = 232, 168
    # Empty quick slots use a single dash in the same 24-pixel square.
    idx[y:y+24, x:x+24] = 0
    idx[y+11:y+15, x+6:x+19] = ink(8)
    idx[y+11:y+13, x+6:x+18] = ink(184)
    return rh.put(data, idx)


def make_item(item):
    font = (Path(__file__).resolve().parents[1] / 'code/subtitle/eu_font.rh2').read_bytes()
    members = []
    for name, size, raw in bp.r_unpack(item):
        if name in NAMES:
            data = atlas(bp.member_dec(raw), NAMES[name], font)
            raw = b'1\0\0\0' + lz.compress(data)[4:]
            if bp.member_dec(raw) != data:
                raise ValueError(name)
        members.append((name, size, raw))
    if not NAMES.keys() <= {n for n, _, _ in members}:
        raise ValueError('Missing weapon graphics')
    result = bp.r_pack(members)
    if bp.r_unpack(result) != members or len(result) > len(item):
        raise ValueError('Item archive failed verification')
    return result


def tutorial(elf):
    # Only change the tutorial call. Copy the position-independent prologue
    # into the Japanese message switch bypassed by the English build.
    if hashlib.sha1(elf).hexdigest() != 'a0d4bef9acbb42e967fb7d5093088f55065d4297':
        raise ValueError('Expected the English waterwheel test executable')
    data = bytearray(elf)
    addr = 0x22fc68
    target = 0x6d4138
    pos = addr - 0x1ff000
    start = 0x2f7200 + target - 0x6d3200
    data[pos:pos+60] = data[start:start+60]
    # Use neutral GS modulation to preserve the typeface's gray edges.
    struct.pack_into('<III', data, pos+60, 0x3c020080, 0x08000000 | ((target+68) >> 2), 0x34428080)
    struct.pack_into('<I', data, 0x232bfc-0x1ff000, 0x0c000000 | (addr >> 2))
    # Goku records 61 and 62 share IDs with 47 and 48. The test build
    # collapsed the wording of PAL records 64/65 into that of 49/50.
    for index, action in enumerate(('Press the ', 'Hold the ')):
        suffix = ' down' if index else ''
        text = (fw(action) + '$4' + fw(' button' + suffix) + '$/' + fw('to home in!')).encode('cp932')
        slot = 0x22fd00 + 80*index
        if len(text) >= 80:
            raise ValueError('Tutorial text overflow')
        struct.pack_into('<80s', data, slot-0x1ff000, text)
        struct.pack_into('<I', data, 0x303d0c + 8*index, slot)
    return data


def edit(payload, old, new):
    parts = bp.ncb_list(payload)
    index, off, size = next((i, o, s) for i, (n, o, s) in enumerate(parts) if n == 'item.r')
    if payload[off:off+size] != old:
        raise ValueError('Unexpected item archive')
    result = bytearray(payload)
    result[off:off+size] = new.ljust(size, b'\0')
    struct.pack_into('<I', result, 4+32*index+28, len(new))
    return bytes(result)


def patch(iso, dst, old, new, paths):
    for path in paths:
        entry = iso.find(path)
        raw = iso.read_file(entry)
        if path.endswith('.PSS'):
            expected = edit(br.extract(raw), old, new)
            result = br.remux(raw, expected)
            if br.extract(result) != expected or br.remux(result, b'') != br.remux(raw, b''):
                raise ValueError(path)
        else:
            result = edit(raw, old, new)
        dst.seek(entry.lba*2048)
        dst.write(result)


def build(source, output):
    with Iso(str(source)) as iso:
        exe = iso.find('/SLPM_650.08')
        code = tutorial(iso.read_file(exe))
        peace = '/EFF/PEACE.NCB'
        data = iso.read_file(peace)
        old = next(data[o:o+s] for n, o, s in bp.ncb_list(data) if n == 'item.r')
        new = make_item(old)
        movies = [e.path for e in iso.files() if e.path.endswith('.PSS') and '_' in e.path]
        if len(movies) != 66:
            raise ValueError('Unexpected movie set')
        with output.open('xb') as dst, source.open('rb') as src:
            shutil.copyfileobj(src, dst, 8 << 20)
            patch(iso, dst, old, new, [peace] + movies)
            dst.seek(exe.lba*2048)
            dst.write(code)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wheel_iso', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    build(args.wheel_iso, args.output)
