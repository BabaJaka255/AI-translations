import struct
R=open('rom/original.z64','rb').read()
BOOT=(0x1000,0x101000,0x80000400)
def w(o): return struct.unpack_from('>I',R,o)[0]
def funcstart(ram):
  o=ram-0x80000400+0x1000
  while True:
    x=w(o)
    if (x>>16)==0x27bd and (x&0x8000): return o-0x1000+0x80000400
    o-=4
def callers(ram,rng=(0x1000,0x101000),delta=0x80000400-0x1000):
  t=0x0c000000|((ram>>2)&0x3ffffff); out=[]
  for o in range(rng[0],rng[1],4):
    if w(o)==t: out.append(o)
  return out
