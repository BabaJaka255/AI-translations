"""Run from the corrected src directory, passing a patched SFC image."""
from pathlib import Path
import csv,struct,sys,zlib,hashlib,textwrap
sys.path.insert(0,'tools')
from build_font import ENC
b=Path(sys.argv[1]).read_bytes()
inv,check=struct.unpack_from('<HH',b,0x7fdc)
assert len(b)==2097152 and inv^check==65535 and check==sum(b)%65536
with open('script/script.tsv',encoding='utf8') as f:
    rows={e['id']:e['english'] for e in csv.DictReader(f,delimiter='\t')}
assert len(rows)==158 and all(rows.values())
for i in range(15):
    op,addr,bank=struct.unpack_from('<BHB',b,0xe0e7+i*6)
    assert op==191 and bank==32 and addr>=32768
    o=0x100000+addr-32768+231
    for j in range(5):
        end=b.index(240,o)
        lines=textwrap.wrap(rows[f'spot{i+1:02}_l{j+1}'],21)
        assert 1<=len(lines)<=2
        expected=''.join(line.ljust(32) for line in lines[:-1])+lines[-1]
        assert b[o:end]==bytes(ENC[ch] for ch in expected),(i,j)
        o=end+1
    assert o<=0x107000
for m in [0x40000,0xA0800,0x37800,0x87800,0x40800]:
    chars={v:k for k,v in ENC.items()}
    chars[0]=' '
    lines=[]
    for r in range(2,13):
        codes=[(struct.unpack_from('<H',b,m+2*(32*c+r))[0]&1023)-256 for c in range(1,31)]
        lines.append(''.join(chars[v] if v>=0 else ' ' for v in codes).strip())
    assert ' '.join(' '.join(lines).split())==' '.join(rows[f'story_{m:06X}'].replace(r'\n',' ').split()),hex(m)
print('75 tips and 5 story pages passed',hex(zlib.crc32(b)),hashlib.sha1(b).hexdigest())
