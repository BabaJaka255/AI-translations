import sys,numpy as np
from PIL import Image
def load(path):
  out={};L=open(path,encoding='latin1').read().split('\n');i=0
  asc=14
  for l in L:
    if l.startswith('FONT_ASCENT'): asc=int(l.split()[1])
  while i<len(L):
    l=L[i]
    if l.startswith('ENCODING'): enc=int(l.split()[1])
    elif l.startswith('BBX'): bw,bh,bx,by=map(int,l.split()[1:])
    elif l=='BITMAP':
      rows=[];i+=1
      while L[i]!='ENDCHAR': rows.append(int(L[i],16));i+=1
      a=np.zeros((16,16),np.uint8);nb=len(L[i-1])*4 if rows else 8
      top=asc-(by+bh)
      for y,rw in enumerate(rows):
        for x in range(bw):
          if rw>>(nb-1-x)&1:
            yy=top+y;xx=bx+x
            if 0<=yy<16 and 0<=xx<16:a[yy,xx]=1
      out[enc]=a
    i+=1
  return out
def vwf(f,space=4):
  g={}
  for c in range(0x20,0x7f):
    a=f.get(c)
    if a is None: continue
    cols=np.nonzero(a.any(0))[0]
    if c==0x20 or len(cols)==0: g[c]=(np.zeros((16,space),np.uint8),space); continue
    b=a[:,cols[0]:cols[-1]+1]; g[c]=(b,b.shape[1]+1)
  return g
def render(g,text,W=256):
  img=np.zeros((16*len(text),W),np.uint8)
  for li,t in enumerate(text):
    x=0
    for ch in t:
      b,w=g[ord(ch)]
      if x+b.shape[1]>W: break
      img[li*16:li*16+16,x:x+b.shape[1]]|=b; x+=w
  return img
if __name__=='__main__':
  txt=["Shigesato: Hey, <name>! You heard of","the legendary River King? It's a redspot","trout that grew huge in the sea, and it","comes back up the river to spawn. 1,500 yen."]
  ims=[]
  for p in sys.argv[1:]:
    im=render(vwf(load(p)),txt); ims.append(im); ims.append(np.zeros((4,256),np.uint8))
  a=np.vstack(ims)
  Image.fromarray(((1-a)*255).astype('uint8')).resize((512*2,a.shape[0]*4),Image.NEAREST).save('sample.png')
  print([sum(vwf(load(p))[ord(c)][1] for c in txt[1]) for p in sys.argv[1:]])
