"""Verify each PAL60 candidate in memory, without building or writing a disc."""
import argparse
import csv
import hashlib
import re
import struct
from pathlib import Path
import b7_pal60 as base
import b7_remux as pss
import b7_peace as archive


def inspect(movie):
    video = bytearray()
    pts = []
    audio = 0
    for pack in pss.split_packs(movie):
        if pack == b'\0\0\1\xb9':
            continue
        if not pack.startswith(b'\0\0\1\xba'):
            raise ValueError("bad pack header")
        i = 14 + (pack[13] & 7)
        while i + 6 <= len(pack) and pack[i:i+3] == b'\0\0\1':
            sid = pack[i+3]
            end = i + 6 + int.from_bytes(pack[i+4:i+6], 'big')
            if end > len(pack):
                raise ValueError("PES overrun")
            start = i + 9 + pack[i+8] if sid in (224, 189) else i+6
            if sid == 224:
                video.extend(pack[start:end])
                if pack[i+7] & 128:
                    a,b,c,d,e = pack[i+9:i+14]
                    pts.append(((a&14)<<29)+(b<<22)+((c>>1)<<15)+(d<<7)+(e>>1))
            elif sid == 189 and pack[start+1] != 144:
                audio += end-start
            i = end
    headers = {int.from_bytes(video[m.end():m.end()+4], 'big')
               for m in re.finditer(b'\0\0\1\xb3', video)}
    h, = headers
    fps = {3:25, 4:30000/1001, 5:30}[h&15]
    frames = video.count(b'\0\0\1\0')
    return dict(width=h>>20, height=h>>8&4095, fps=round(fps,5),
                frames=frames, seconds=round(frames/fps,5),
                pts_span=round((max(pts)-min(pts))/90000,5) if pts else '',
                audio_payload=audio)


def digest(movie):
    sha = hashlib.sha256()
    for block in base.media(movie):
        sha.update(block)
    return sha.hexdigest()


def audit(eu, jp, out):
    files = {e.path:e for e in eu.files() if e.path.endswith('.PSS')}
    if set(files) != {e.path for e in jp.files() if e.path.endswith('.PSS')} or len(files)!=94:
        raise ValueError("unexpected movie inventory")
    starts = sorted({e.lba for e in eu.files()} | {eu.volume_sectors})
    for path, entry in sorted(files.items()):
        pal = eu.read_file(path)
        source = jp.read_file(path)
        data = pss.extract(pal)
        members = archive.ncb_list(data) if data else []
        last = max((o+n for _,o,n in members), default=0)
        if last > len(data):
            raise ValueError(path)
        result = pss.remux(source, data)
        test = pss.extract(result)
        media = digest(source)
        if digest(result)!=media or not test.startswith(data) or any(test[len(data):]):
            raise ValueError(path)
        row = dict(movie=path)
        for name, movie in [('eu', pal), ('jp', source)]:
            row.update({name+'_'+k:v for k,v in inspect(movie).items()})
        slot = (next(x for x in starts if x>entry.lba)-entry.lba)*2048
        row.update(delta_seconds=round(row['jp_seconds']-row['eu_seconds'],5),
                   eu_bytes=len(pal),jp_bytes=len(source),out_bytes=len(result),
                   extra_packs=(len(result)-len(source))//16384,
                   slot_bytes=slot,overflow=max(0,len(result)-slot),
                   members=len(members),eu_data=len(data),last_end=last,
                   zero_tail=len(test)-len(data),media_sha256=media,
                   data_sha256=hashlib.sha256(data).hexdigest() if data else '',
                   output_sha256=hashlib.sha256(result).hexdigest())
        if not out.tell():
            writer = csv.DictWriter(out, fieldnames=row)
            writer.writeheader()
        writer.writerow(row)
        out.flush()
        del pal,source,data,result,test


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('europe','japan','csv'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    base.verify(args.europe,base.EU)
    base.verify(args.japan,base.JP)
    with base.Iso(str(args.europe)) as eu, base.Iso(str(args.japan)) as jp, args.csv.open('x',newline='') as f:
        audit(eu,jp,f)
