"""Run from the corrected src with the clean original in rom/ and the test IPS as argument."""
from pathlib import Path
import sys,struct,json,pickle,hashlib,zlib
sys.path.insert(0,'build')
import paths as P,knt2lib as k,user_edits as u
d=Path(P.ROM).read_bytes()
assert zlib.crc32(d)==0x716d3eff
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
assert len(a)==2097152 and cs^inv==65535 and cs==sum(a)%65536
actual={}
for i in range(0x180200,0x182000,6):
    p,q,b=struct.unpack_from('<HHH',a,i)
    if p==65535:break
    assert 49<=b<=50 and q>=32768 and p+0x20000 not in actual
    off=b*32768+(q&32767)
    actual[p+0x20000]=bytes(a[off:a.index(0,off,(b+1)*32768)])
keys=sorted(actual)
assert keys==list(actual)
for j in range(128):
    assert struct.unpack_from('<H',a,0x180000+j*2)[0]==6*sum(x<0x28000+j*256 for x in keys)
import re
def enc(t):
    return re.sub(r'\{([0-9A-F]{2})\}',lambda m:chr(int(m[1],16)),t.replace('\n',chr(204))).encode('latin1')
expected={}
for e in json.loads(Path('script/script.json').read_text('utf8')):
    i=e['id']
    if i in u.EN_USER:
        expected[int(e['snes'][3:],16)+0x20000]=(b'' if i in range(6,10) else bytes([223]))+enc(u.EN_USER[i])
print('Dialogue',len(expected))
z=pickle.load(open('data/zones.pkl','rb'))
z['bait'].append((0x29fe7,0x29fea))
z['lure'].extend((0x2a5ec+8*i,0x2a5f3+8*i) for i in range(13))
single,kanji=k.load_single(),k.load_kanji()
descs={0x20000+struct.unpack_from('<H',d,0x28018+23*i+19)[0] for i in range(66)}
for group in z.values():
    for s,e in group:
        jp=k.decode(d,s,e,single,kanji)
        if jp.strip() and s not in descs:expected[s]=bytes([223])+enc(u.Z_USER[jp])
print('With names',len(expected))
for i,t in u.FD_USER.items():
    s=0x20000+struct.unpack_from('<H',d,0x28018+23*i+19)[0]
    lines=actual[s][1:].split(bytes([204]))
    assert actual[s][0]==223 and len(lines)<=4 and len(lines[0])<=22 and max(map(len,lines))<=27
    assert b' '.join(lines)==t.encode()
    expected[s]=actual[s]
assert expected==actual and len(actual)==1003
print(len(actual),hex(cs),hex(zlib.crc32(a)),hashlib.sha1(a).hexdigest())
