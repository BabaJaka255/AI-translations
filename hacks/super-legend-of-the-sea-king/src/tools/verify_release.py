"""Run from the corrected src with the clean original in rom/ and the test IPS as argument."""
from pathlib import Path
import sys,struct,json,pickle,hashlib,zlib
sys.path.insert(0,'build')
import paths as P, csv
d=Path(P.ROM).read_bytes()
assert zlib.crc32(d)==0xc985f568
a=bytearray(d)
with open(sys.argv[1],'rb') as f:
    assert f.read(5)==b'PATCH'
    while (o:=f.read(3))!=b'EOF':
        assert len(o)==3
        o=int.from_bytes(o,'big')
        n=int.from_bytes(f.read(2),'big')
        if n:
            data=f.read(n)
            assert len(data)==n
        else:
            n=int.from_bytes(f.read(2),'big')
            data=f.read(1)*n
        if o+n>len(a):a.extend(bytes(o+n-len(a)))
        a[o:o+n]=data
    assert not f.read()
inv,cs=struct.unpack_from('<HH',a,0x7fdc)
assert len(a)==4194304 and cs^inv==65535 and cs==sum(a)%65536
actual={}
offset=0x200200
for bank in (0x86,0x87):
    base=offset-0x200200
    keys=[]
    while True:
        p,q,b=struct.unpack_from('<HHH',a,offset)
        offset+=6
        if p==65535: break
        assert p>=32768 and q>=32768 and 193<=b<=194
        keys.append(p)
        start=(b-128)*32768+q-32768
        assert a[start]==223
        actual[bank,p]=bytes(a[start+1:a.index(0,start,(b-127)*32768)])
    assert keys==sorted(set(keys))
    for j in range(128):
        index=struct.unpack_from('<H',a,0x200000+(bank-134)*256+j*2)[0]
        assert index==base+6*sum(x<(128+j)*256 for x in keys)
import re
def rows(f):
    with open('script/'+f+'.tsv',encoding='utf-8-sig') as stream:
        yield from csv.DictReader(stream,delimiter='\t')
def enc(text):
    return re.sub(r'\{([0-9A-F]{2})\}',lambda m:chr(int(m[1],16)),text.replace(r'\n',chr(204))).encode('latin1')
expected={}
for r in rows('script'):
    i=int(r['id'])
    if i in (4,5,6,7,9,462,463,464,465,466,467,468,704):continue
    ptr=int(r['location'][3:7],16)
    text=r['english']
    if i==3:
        for pos,t in zip((0,8,12,14),text.split(' | '),strict=True):
            expected[134,ptr+pos]=enc(t)
    else:expected[134,ptr]=enc(text)
for r in rows('names'):
    expected[134,int(r['id'][3:],16)]=enc(r['english'])
for r in rows('fish'):
    part=r['id'].split('_')[1]
    pos=['name','alias','desc','cook'].index(part)
    ptr=struct.unpack_from('<H',d,int(r['location'][-6:],16)+2*pos)[0]
    if not r['english']:
        assert d[0x30000+ptr:0x30000+ptr+2]==bytes([12,0])
        continue
    key=(135,ptr)
    if part=='desc':
        lines=actual[key].split(bytes([204]))
        assert len(lines)<=4 and len(lines[0])<=22 and max(map(len,lines))<=28
        assert b' '.join(lines)==enc(r['english'])
        expected[key]=actual[key]
    else:expected[key]=enc(r['english'])
bad=[k for k in expected.keys()|actual.keys() if actual.get(k)!=expected.get(k)]
print(len(actual),len(expected),bad[:10],hex(cs),hex(zlib.crc32(a)),hashlib.sha1(a).hexdigest())
assert not bad and len(actual)==1241
