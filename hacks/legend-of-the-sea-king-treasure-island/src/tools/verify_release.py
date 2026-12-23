"""Run from the patched src directory with the extracted original files and orig.bin."""
from pathlib import Path as P
import sys, json, struct
sys.path.insert(0, str(P.cwd() / "tools"))
from insert import insert
from textfmt import load_en
from cdsector import form1
d=P('files/SLPS_021.72').read_bytes()
S={x['id']:x for x in json.load(open('out/script_jp.json',encoding='utf8'))}
_,report,words,cells=insert(d,load_en(),S)
a=P(sys.argv[1]).read_bytes()
o=P('orig.bin').read_bytes()
assert len(a)==len(o)==117844608
changed=0
for j in range(0,len(o),2352):
    sector=a[j:j+2352]
    if sector==o[j:j+2352]: continue
    changed+=1
    assert not sector[18]&32 and form1(sector)==sector, j//2352
print(changed,'changed sectors pass')
z=b''.join(a[i*2352+24:i*2352+2072] for i in range(35795,35795+len(d)//2048))
base=0x8000f800
def read(fmt,addr):
    return struct.unpack_from('<'+fmt,z,int(addr,16)-base)[0]
count=0
bad=[]
for i,w in words.items():
    x=S[i]
    targets=[]
    for r in x['refs']:
        count+=1
        if r['kind']=='code':
            target=(read('H',r['at'])<<16)+read('H' if r['op']==13 else 'h',r['at2'])
        else:
            target=read('I',r['at'])
        targets.append(target)
    for t in targets or [int(x['addr'],16)]:
        if not z.startswith(struct.pack('<%dH'%len(w),*w),t-base): bad.append((i,hex(t)))
print(len(words),'records',count,'references',len(bad),'failures',bad[:10])
assert not bad
