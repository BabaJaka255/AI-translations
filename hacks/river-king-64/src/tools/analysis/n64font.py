import struct
from PIL import Image
R=open('rom/original.z64','rb').read()
def ram2rom(a): return a-0x80000000+0xc00
KB=0x800a1998; SB=0x800abdc8
def glyph(idx, kanji=True, rom=R):
  p=idx>>1
  if kanji: base=ram2rom(KB); wi=((p>>4)<<8)+(p&15); stride=16
  else: base=ram2rom(SB); wi=((p>>2)<<6)+(p&3); stride=4
  g=[]
  for y in range(16):
    w=struct.unpack_from('>I',rom,base+4*(wi+y*stride))[0]
    h=(w>>16) if idx%2==0 else (w&0xffff)
    g.append([1-((h>>(15-x))&1) for x in range(16)])
  return g
def sheet(idxs,kanji,cols=16,scale=3,label=True):
  from PIL import ImageDraw
  cw=18*scale; ch=18*scale+(10 if label else 0)
  rows=(len(idxs)+cols-1)//cols
  im=Image.new('L',(cols*cw,rows*ch),40); d=ImageDraw.Draw(im)
  for n,i in enumerate(idxs):
    g=glyph(i,kanji); x0=(n%cols)*cw; y0=(n//cols)*ch
    for y in range(16):
      for x in range(16):
        d.rectangle([x0+x*scale,y0+y*scale,x0+x*scale+scale-1,y0+y*scale+scale-1],fill=0 if g[y][x] else 255)
    if label: d.text((x0,y0+16*scale+1),'%03X'%i,fill=200)
  return im
