"""Run with Python from src. Pass the BPS made from the current script."""
import sys,struct,json,hashlib
from pathlib import Path
sys.path[:0]=['tools','toolkit']
from rhtk import patch,n64
from build import enc_text,split_parts
d=Path("rom/original.z64").read_bytes()
assert hashlib.sha1(d).hexdigest()=="a33d47bf0007467c7380c9a37d9a0c30abc67df5"
a=patch.bps_apply(d,Path(sys.argv[1]).read_bytes())
assert a==n64.fix_crc(a)[0] and len(d)==len(a)
bank=a[0xf00000:]
assert bank[:4]==b'ENG1'
count=struct.unpack_from('>I',bank,4)[0]
def lookup(i):
    assert i<count
    p,l=struct.unpack_from('>II',bank,8+i*8)
    l &= 0xffffff
    assert p%8==0 and p+l<=len(bank) and l
    return bank[p:p+l]
bad=[]
total=0
for f in Path('script').glob('*.json'):
    for e in json.loads(f.read_text(encoding='utf8'))['entries']:
        if e['notes'].startswith('SKIP'):continue
        total+=1
        off=int(e['offset'],16)
        if e['id'] in {f'system_{i:04}' for i in range(307,313)}:
            # The six editable default names are native keyboard codes.
            alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
            name=bytes(48+alphabet.index(c) for c in e['en'])+bytes(1)
            assert a.startswith(name,off),e['id']
            continue
        end=off+e['length']
        expected=split_parts(e['en'].removesuffix('{cont}'))
        for part in expected:
            c=a[off]
            off+=1
            if c==0xec:
                value=lookup(112*(a[off]-128)+a[off+1]-128)
                off+=2
            elif c==0x1c:
                value=lookup(5900+a[off]-128)
                off+=1
            else:
                value=c
            if value!=(part if isinstance(part,int) else enc_text(part)):
                bad.append((e['id'],value,part))
                break
        else:
            if off>end or (not e['en'].endswith('{cont}') and (off>=end or a[off]!=0)):
                bad.append((e['id'],'terminator'))
print(hashlib.sha1(a).hexdigest(),total,len(bad),bad[:5])
assert not bad
