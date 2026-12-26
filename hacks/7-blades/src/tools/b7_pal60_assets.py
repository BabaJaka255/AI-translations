"""Inventory PS2 texture headers and compare audio payloads for PAL60."""
import csv
import hashlib
import struct
from pathlib import Path
import b7_pal60 as base
import b7_remux as pss
import b7_peace as archive
import b7_lz


def audio(movie):
    sha = hashlib.sha256()
    size = 0
    for pack in pss.split_packs(movie):
        if len(pack)<14:
            continue
        i = 14 + (pack[13]&7)
        while i+6 <= len(pack) and pack[i:i+3]==b'\0\0\1':
            end = i+6+int.from_bytes(pack[i+4:i+6],'big')
            if pack[i+3]==189:
                start = i+9+pack[i+8]
                if pack[start+1]!=144:
                    sha.update(pack[start+4:end])
                    size += end-start-4
            i = end
    return size, sha.hexdigest()


def textures(iso, sounds):
    cache = {}
    output = {}
    for e in iso.files():
        if e.path.endswith('.PSS'):
            movie = iso.read_file(e)
            sounds[e.path] = audio(movie)
            data = pss.extract(movie)
            del movie
        elif e.path.endswith('.NCB') and 'SUBTITLE' not in e.path:
            data = iso.read_file(e)
        else:
            continue
        if not data:
            continue
        for name, off, length in archive.ncb_list(data):
            if not name.lower().endswith(('.r','.rh2')):
                continue
            raw = data[off:off+length]
            key = hashlib.sha256(raw).digest()
            if key not in cache:
                dims = {}
                if name.lower().endswith('.r'):
                    items = ((n,archive.member_dec(r)) for n,_,r in archive.r_unpack(raw)
                             if n.lower().endswith('.rh2'))
                else:
                    items = [('', b7_lz.decompress(raw) if raw.startswith(b'1.\\.') else raw)]
                for sub, image in items:
                    wh = struct.unpack_from('<HH',image,84)
                    dims[sub] = ('%dx%d'%wh, hashlib.sha256(image).hexdigest())
                cache[key] = dims
            for sub, pair in cache[key].items():
                output[e.path+'|'+name+('|'+sub if sub else '')] = pair
    return output


def scan(eu, jp, folder):
    es, js = {}, {}
    a,b = textures(eu,es), textures(jp,js)
    with (folder/'textures.csv').open('x',newline='') as f:
        w=csv.writer(f)
        w.writerow(['asset','eu','jp','comparison'])
        for k in sorted(a.keys() | b.keys()):
            x,y = a.get(k,('',None)), b.get(k,('',None))
            w.writerow([k,x[0],y[0],'JP only' if not x[0] else 'EU only' if not y[0]
                        else 'same' if x==y else 'art or header' if x[0]==y[0] else 'dimensions'])
    with (folder/'sound.csv').open('x',newline='') as f:
        w=csv.writer(f)
        w.writerow(['movie','eu_bytes','eu_sha256','jp_bytes','jp_sha256'])
        for k in sorted(es):
            w.writerow([k,*es[k],*js[k]])


if __name__=='__main__':
    import sys
    with base.Iso(sys.argv[1]) as eu, base.Iso(sys.argv[2]) as jp:
        scan(eu,jp,Path(sys.argv[3]))
