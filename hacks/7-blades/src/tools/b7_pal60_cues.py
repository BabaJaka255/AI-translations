"""Check European caption bounds against PAL60's 14-pixel movie font."""
import csv
import sys
from pathlib import Path
import b7_pal60 as base
import b7_lz
import b7_ncb
import b7_sub


def check(europe, manifest, output):
    with base.Iso(str(europe)) as iso:
        data = iso.read_file('/EFF/SUBTITLE.NCB')
        pos = 0x43e410-0x1ff000
        font = iso.read_file(base.BOOT)[pos:pos+512]
    entries = b7_ncb.entries(data)
    ends = sorted({o for _,o,_ in entries} | {len(data)})
    scripts = {n:b7_sub.parse(b7_lz.decompress(data[o:next(x for x in ends if x>o)]))
               for n,o,_ in entries}

    def width(s):
        # EE 2ef3d0 measures the string using two bearings per byte.
        return sum(7 if c==' ' else 22-sum(font[(ord(c)-32)*2:(ord(c)-32)*2+2])
                   for c in s)

    with manifest.open(newline='') as source, output.open('x',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['movie','language','cue','start','end','width','lines',
                         'end_minus_frames','special','placeholder'])
        for row in csv.DictReader(source):
            for lang in ['GSC','GSF','GSG']:
                key = Path(row['movie']).stem.split('_')[0]+'.'+lang
                for i, cue in enumerate(scripts.pop(key,[])):
                    lines = cue['text'].rstrip('\n').split('\n')
                    special = ' '.join(hex(ord(c)) for c in cue['text'] if 127<=ord(c)<160)
                    writer.writerow([row['movie'],lang,i+1,cue['start'],cue['end'],
                                     max(map(width,lines)),len(lines),
                                     cue['end']-int(row['jp_frames']),special,
                                     int((cue['start'],cue['end'])==(106170,107970))])
    if scripts:
        raise ValueError('Unmatched subtitle scripts',list(scripts))


if __name__=='__main__':
    check(*map(Path,sys.argv[1:]))
