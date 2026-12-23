"""Run from src with clean ISO, test ISO and the supplied JSON pair map."""
import sys, json, struct, hashlib, unicodedata
from pathlib import Path
sys.path[:0]=['tools','toolkit']
from rhtk import ps2
from c3pac import pac_read,lzs_decompress,file_sums
from c3_glyphs import encode
src,dst,pairfile=sys.argv[1:]
pairs=json.load(open(pairfile))
E,C=[json.loads(Path('script',f+'.json').read_text('utf8'))['entries'] for f in ('elf','cn3')]
def read(file):
    with ps2.Iso(file) as iso:
        return [iso.read_file(n) for n in ('SLPM_623.22','PAC/CN3.PAC','PAC/LAYOUT.PAC')]
def unpack(data):
    return [lzs_decompress(m) if m.startswith(b'LZS\0') else m for m in pac_read(data)]
original,cn0,lay0=read(src)
elf,cn,lay=read(dst)
bad=[]
for e in E:
    i=e['id']
    if not e.get('en') or e.get('skip') or i in (645,646):continue
    text=encode(e['en'],{} if e.get('nopairs') else pairs)
    offsets=[int(e['offset'],16)]
    if e.get('repoint'):
        offsets=[struct.unpack_from('<I',elf,int(p,16))[0]-0x10f000 for p in e['pointers']]
    if i==429:
        offsets=[(struct.unpack_from('<H',elf,h)[0]<<16)+struct.unpack_from('<h',elf,l)[0]-0x10f000
                 for h,l in [(0x48058,0x48064),(0x481cc,0x481d0)]]
    if not offsets or any(not elf.startswith(text+bytes(1),o) for o in offsets):bad.append(('elf',i))
for o,t in [(0x420be8,'Vil.'),(0x425a90,'¥0')]:
    assert elf.startswith(encode(t,pairs)+bytes(1),o)
assert unicodedata.normalize('NFKC',elf[0x4238c8:0x423902].decode('cp932')).strip()=='The Conveni 3  Owner Data'
assert original[0x4238b0:0x4238c8]==elf[0x4238b0:0x4238c8]
before,after=unpack(cn0),unpack(cn)
count=0
for e in C:
    if not e['en']:continue
    for m,o,_ in e['where']:
        pos=int(o,16)
        start=pos-e.get('lead',0)
        year=before[m][start:pos].decode('ascii').strip()
        data=encode(e['en'].replace('{y}',year),{} if e.get('nopairs') else pairs)
        if not after[m].startswith(data+bytes(1),start):bad.append(('cn3',e['id'],m,o))
        count+=1
print('CN3 sites',count,'mismatches',len(bad),bad[:8])
for data in (lay,cn):
    assert struct.pack('<III',*file_sums(data)) in elf
old,new=unpack(lay0),unpack(lay)
assert new[0]==old[0] and len(new)==21
def field(r,p):
    return unicodedata.normalize('NFKC',r[p:p+32].rstrip(bytes(1)).decode('cp932'))
for i in range(1,21):
    x,y=old[i],new[i]
    assert x[:0x3016]==y[:0x3016] and x[0x3056:]==y[0x3056:]
    assert field(y,0x3016)=='Layout '+field(x,0x3016)[-2:]
    assert field(y,0x3036)==('Hamster' if field(x,0x3036) else '')
print('Layout and archive checks passed')
assert not bad
