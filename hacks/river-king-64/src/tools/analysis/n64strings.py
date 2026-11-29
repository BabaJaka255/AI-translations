import struct,sys,json,pickle
sys.path.insert(0,'tools/analysis')
from n64tbl import S,K,dec
R=open('rom/original.z64','rb').read()
def w(o): return struct.unpack_from('>I',R,o)[0]
SEGS=[('boot',0x1000,0x101000,0x80000400)]
OV=[(0xbdd60,0xc2bc0,0x8037d000),(0xc2bc0,0xcd010,0x8037d000),(0xcd010,0xdcc40,0x8037d000),(0xdcc40,0xdeac0,0x8037d000),(0xdeac0,0xe3730,0x8037d000),(0xe3730,0xebda0,0x8037d000),(0xebda0,0xf0cb0,0x8037d000),(0xf0cb0,0xf3c80,0x8037d000),(0xf3c80,0xf6aa0,0x8037d000),(0xf6aa0,0xf8b10,0x8037d000),(0xf8b10,0xfb2d0,0x8037d000),(0xfb2d0,0xfbb30,0x8037d000),(0xfbb30,0x104da0,0x80381960),(0x104da0,0x10ef00,0x80381960),(0x10ef00,0x111600,0x8037d000),(0x129e50,0x12a4a0,0x8037d000),(0x1970c0,0x20d7c0,0x801e1df0),(0x2bee50,0x30a600,0x801e1df0),(0x376360,0x37bf30,0x801e1df0),(0x37bf30,0x4364a0,0x801f79d0),(0x580640,0x59f3a0,0x801e1df0),(0x6d5cd0,0x7ce6d0,0x801e1df0),(0x7ce6d0,0x8221e0,0x801e1df0),(0x960510,0x97aea0,0x801e1df0),(0x97aea0,0xa00830,0x801e1df0),(0xa009f0,0xa10660,0x80153210)]
for a,b,c in OV: SEGS.append(('ov%06X'%a,a,b,c))
VALID=set(S)|{0,1,6,3,4,5,7,8,10}
def valid_text(o,end):
  # returns length incl terminator, or None
  i=o;nk=0;n=0
  while i<end:
    c=R[i]
    if c==0: break
    if 0xf0<=c<=0xf5:
      k=((c-0xf0)<<8)|R[i+1]
      if k not in K or K[k] is None: return None
      i+=2;nk+=1;n+=1;continue
    if c not in VALID: return None
    if 0x30<=c<=0xeb: nk+=1
    i+=1;n+=1
  if i>=end or n==0 or nk==0: return None
  return i-o+1
def pairs(a,b):
  hi={};out=[]
  for o in range(a,b,4):
    x=w(o);op=x>>26;rs=(x>>21)&31;rt=(x>>16)&31;imm=x&0xffff
    if op==0x0f: hi[rt]=(imm<<16,o)
    elif op in (0x09,0x0d) and rs in hi and o-hi[rs][1]<=64:
      s=(imm-0x10000) if (op==0x09 and imm>=0x8000) else imm
      out.append((hi[rs][1],o,(hi[rs][0]+s)&0xffffffff))
  return out
strings={}  # rom offset -> dict
for name,a,b,ram in SEGS:
  lo,hi_=ram,ram+(b-a)
  refs=[]
  for lo_o,ad_o,v in pairs(a,b):
    if lo<=v<hi_: refs.append(('pair',lo_o,ad_o,v))
  for o in range(a,b,4):
    v=w(o)
    if lo<=v<hi_: refs.append(('word',o,o,v))
  for kind,o1,o2,v in refs:
    rom=v-ram+a
    L=valid_text(rom,b)
    if L is None: continue
    e=strings.setdefault(rom,{'seg':name,'ram':v,'len':L,'refs':[]})
    e['refs'].append((kind,o1,o2))
print(len(strings), sum(e['len'] for e in strings.values()))
import collections
c=collections.Counter(e['seg'] for e in strings.values()); print(c)
pickle.dump(strings,open('work/strings.pkl','wb'))
