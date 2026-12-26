"""Repack the 94 movies using a verified manifest. Apply reviewed 60 Hz timing changes."""
import csv
import hashlib
import shutil
import struct
import sys
from pathlib import Path
import b7_pal60 as base
import b7_pal60_projection as projection
import b7_pal60_udf as udf
import b7_pal60_bridge as bridge
import b7_pal60_2q as yuri
import b7_pal60_2a as goku
import b7_pal60_2u as sky
import b7_pal60_2v as cues
import b7_pal60_doors as doors
import b7_pal60_packets as packets
import b7_pal60_3b as rumble
import b7_pal60_timing as timing
import b7_pal60_phase as phase
import b7_pal60_particles as particles
import b7_remux as pss
from rhtk.ps2 import DVD5_SECTORS

CONFIG = '/SYSTEM.CNF'
PAL_CONFIG = b'BOOT2 = cdrom0:\\SLES_501.09;1\r\nVER = 1.02\r\nVMODE = PAL\r\n'
# Put VMODE before the boot path. Some loaders terminate the buffer at BOOT2.
NTSC_CONFIG = b'VMODE = NTSC\r\n' + PAL_CONFIG.split(b'VMODE')[0]
STARTUP_BYTES = 12 * 2048


def plan(eu, rows):
    groups = []
    current = []
    for entry in sorted(eu.files(), key=lambda e:e.lba):
        if entry.path.endswith('.PSS'):
            current.append(entry)
        elif current:
            groups.append((current, entry.lba))
            current = []
    if current or sum(len(g) for g,_ in groups)!=94 or len(rows)!=94:
        raise ValueError('Unexpected disc layout')
    result = {}
    tail = eu.volume_sectors
    for group, limit in groups:
        cursor = group[0].lba
        sizes = {e.path:(int(rows[e.path]['out_bytes'])+2047)//2048 for e in group}
        excess = sum(sizes.values()) - (limit-cursor)
        if excess>0:
            moved = min((v,k) for k,v in sizes.items() if v>=excess)[1]
            result[moved] = tail
            tail += sizes[moved]
        for e in group:
            if e.path not in result:
                result[e.path] = cursor
                cursor += sizes[e.path]
        if cursor>limit:
            raise ValueError('Group overflow')
    if tail+256>DVD5_SECTORS:
        raise ValueError('Too large for DVD5')
    return result, tail+256


def boot_image(original):
    image = base.executable(original, stage=None)
    # The original Japanese M1 video can leave the European decoder waiting
    # after frame 2994. At the final drain only, snapshot CP0 Count in s2
    # (input remaining is dead). Use the bypassed resizer for the check.
    def jump(a):
        return 0x08000000 | (a >> 2)

    def write(a, w):
        struct.pack_into('<I',image,a-0x1ff000,w)

    write(0x38cfcc,0x40124800)
    write(0x38cff0,jump(0x38c650))
    code = [
        0x10500000+((0x38cff8-0x38c654)//4), 0x8ea30004,  # normal completion
        0x3c08037f, 0x35080004,  # M1 length 0x037f0004
        0x14680000+((0x38cfd0-0x38c664)//4), 0x8f89c7e8,
        0x2d2a0bb2, 0x15400000+((0x38cfd0-0x38c670)//4), 0,  # frame >= 2994
        0x40084800, 0x01124023, 0x00084702, 0x2d080003,  # 0x30000000 counts
        0x15000000+((0x38cfd0-0x38c688)//4), 0, jump(0x38cff8), 0,
    ]
    for i, word in enumerate(code):
        write(0x38c650+4*i,word)
    timing.apply(image, original)
    bridge.apply(image)
    yuri.apply(image)
    goku.apply(image)
    sky.apply(image)
    cues.apply(image)
    doors.apply(image)
    packets.apply(image)
    rumble.apply(image)
    projection.apply(image)
    phase.apply(image)
    particles.apply(image)
    return image


def build(europe, japan, manifest, dest):
    with open(manifest,newline='') as f:
        rows = {r['movie']:r for r in csv.DictReader(f)}
    if dest.exists():
        raise FileExistsError(dest)
    base.verify(europe,base.EU)
    base.verify(japan,base.JP)
    with base.Iso(str(europe)) as eu, base.Iso(str(japan)) as jp:
        reference = jp.read_file('/SLPM_650.08')
        timing.verify_reference(reference)
        phase.verify_reference(reference)
        base.feedback.verify_reference(reference)
        if eu.read_file(CONFIG) != PAL_CONFIG:
            raise ValueError('Unexpected European SYSTEM.CNF')
        startup = jp.read(0, STARTUP_BYTES)
        layout, sectors = plan(eu,rows)
        def field(out,pos,value):
            out.seek(pos)
            out.write(struct.pack('<I',value)+struct.pack('>I',value))
        with dest.open('xb') as out, europe.open('rb') as src:
            shutil.copyfileobj(src,out,2**20)
            out.truncate(sectors*2048)
            # Preserve the RC3N startup tested on a US console. Read the
            # NTSC startup sectors directly from the verified Japanese DVD.
            out.seek(0)
            out.write(startup)
            field(out,16*2048+80,sectors)
            for entry in eu.files():
                k = entry.path
                if k == CONFIG:
                    out.seek(entry.lba * 2048)
                    out.write(NTSC_CONFIG)
                    field(out, entry.rec_pos + 10, len(NTSC_CONFIG))
                    config_lba = entry.lba
                    continue
                if k == base.BOOT:
                    out.seek(entry.lba*2048)
                    boot = boot_image(eu.read_file(entry))
                    out.write(boot)
                if k not in layout:
                    continue
                movie = pss.remux(jp.read_file(k),pss.extract(eu.read_file(k)))
                if len(movie)!=int(rows[k]['out_bytes']) or hashlib.sha256(movie).hexdigest()!=rows[k]['output_sha256']:
                    raise ValueError(k)
                out.seek(layout[k]*2048)
                out.write(movie)
                out.write(bytes(-len(movie)%2048))
                field(out,entry.rec_pos+2,layout[k])
                field(out,entry.rec_pos+10,len(movie))
                del movie
            udf.update(eu, out, {**layout, CONFIG: config_lba},
                       {**rows, CONFIG: {'out_bytes': len(NTSC_CONFIG)}}, sectors)
        with base.Iso(str(dest)) as check:
            udf.verify(eu, check)
            if check.read(0, STARTUP_BYTES) != startup:
                raise ValueError('NTSC startup readback mismatch')
            for entry in check.files():
                k = entry.path
                data = check.read_file(entry)
                if k == CONFIG:
                    ok = data == NTSC_CONFIG
                elif k in rows:
                    ok = hashlib.sha256(data).hexdigest()==rows[k]['output_sha256']
                else:
                    ok = data==(boot if k==base.BOOT else eu.read_file(k))
                if not ok:
                    raise ValueError('Readback mismatch '+k)
    print('Verified full ISO readback',sectors)


if __name__=='__main__':
    build(*map(Path,sys.argv[1:]))
