from pathlib import Path
import struct

def names(f):
 def sector(lba):
  f.seek(lba*2048);return f.read(2048)
 def walk(path,ptr):
  fe=sector(276+ptr)
  size,lba=struct.unpack_from('<II',fe,176+struct.unpack_from('<I',fe,168)[0])
  if fe[27]==5:
   yield path,lba+276,size
   return
  assert fe[27]==4 and size<=2048
  d=sector(lba+276)
  i=0
  while i<size:
   assert d[i:i+2]==b'\x01\x01'
   n=d[i+19];off=i+38+struct.unpack_from('<H',d,i+36)[0]
   if n:
    name=d[off+1:off+n].decode('utf-16-be' if d[off]==16 else 'ascii')
    yield from walk(path+'/'+name.upper(),struct.unpack_from('<I',d,i+24)[0])
   i=(off+n+3)&~3
  assert i==size
 return list(walk('',struct.unpack_from('<I',sector(276),404)[0]))
if __name__=='__main__':
 import sys
 sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
 from b7_pal60 import Iso
 for k in [Path(sys.argv[1])]:
  with k.open('rb')as f,Iso(str(k))as disc:
   files=names(f)
   other=[(e.path,e.lba,e.size)for e in disc.files()]
   print(len(files),len(other),list(set(files)-set(other))[:3])
   assert sorted(files)==sorted(other)
