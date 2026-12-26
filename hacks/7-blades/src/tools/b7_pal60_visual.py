"""Decode video frames and compare co-timed low-resolution luma samples."""
import csv
import statistics
import subprocess
import sys
import b7_pal60 as base


def samples(data):
    video = bytearray()
    for pack in base.pss.split_packs(data):
        if len(pack)<14:
            continue
        i = 14 + (pack[13]&7)
        while i+6<=len(pack) and pack[i:i+3]==b'\0\0\1':
            end = i+6+int.from_bytes(pack[i+4:i+6],'big')
            if pack[i+3]==224:
                video.extend(pack[i+9+pack[i+8]:end])
            i = end
    header = video.index(b'\0\0\1\xb3')
    fps = {3:25,4:30000/1001,5:30}[video[header+7]&15]
    cmd = ['ffmpeg','-loglevel','error','-threads','2','-f','mpegvideo','-i','pipe:0',
           '-an','-vf','scale=32:16:flags=area','-fps_mode','passthrough','-pix_fmt','gray','-f','rawvideo','pipe:1']
    pixels = subprocess.run(cmd,input=video,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if pixels.returncode:
        raise ValueError(pixels.stderr[:500])
    error = pixels.stderr.decode(errors='replace').splitlines()
    raw = pixels.stdout
    count = len(raw)//512
    positions = [int((i*.5+.25)*fps)*512 for i in range(round(count*2/fps))]
    return [raw[i:i+512] for i in positions],count,('; '.join(x.split('] ')[-1] for x in error[:2]))


if __name__=='__main__':
    with base.Iso(sys.argv[1]) as eu, base.Iso(sys.argv[2]) as test, open(sys.argv[3],'x',newline='') as f:
        w = csv.writer(f)
        w.writerow(['movie','EU samples','output samples','median MAE','peak MAE','peak time s','MAE above 15','eu decoded','output decoded','eu error','output error'])
        for entry in eu.files():
            k = entry.path
            if not k.endswith('.PSS'):
                continue
            (a,na,ea),(b,nb,eb) = samples(eu.read_file(k)),samples(test.read_file(k))
            if not a or not b:
                raise ValueError('No samples for '+k)
            scores = [sum(abs(p-q) for p,q in zip(x,y))/512 for x,y in zip(a,b)]
            w.writerow([k,len(a),len(b),round(statistics.median(scores),2),round(max(scores),2),
                        scores.index(max(scores))*.5+.25,sum(x>15 for x in scores),na,nb,ea,eb])
            f.flush()
