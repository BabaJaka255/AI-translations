import numpy as np, sys, json, pickle
sys.path.insert(0,'tools/analysis')
import n64font
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy.ndimage import gaussian_filter, shift
def bdf(path):
  out={}; cur=None
  L=open(path,encoding='latin1').read().split('\n'); i=0
  while i<len(L):
    l=L[i]
    if l.startswith('ENCODING'): enc=int(l.split()[1])
    elif l.startswith('BBX'): bw,bh,bx,by=map(int,l.split()[1:])
    elif l=='BITMAP':
      rows=[]; i+=1
      while L[i]!='ENDCHAR': rows.append(int(L[i],16)); i+=1
      a=np.zeros((16,16)); nb=(bw+7)//8*8
      top=14-(by+bh)
      for y,rw in enumerate(rows):
        for x in range(bw):
          if rw>>(nb-1-x)&1:
            yy=top+y; xx=bx+x
            if 0<=yy<16 and 0<=xx<16: a[yy,xx]=1
      hi,lo=enc>>8,enc&0xff
      try:
        ch=bytes([hi|0x80,lo|0x80]).decode('euc_jp'); out[ch]=a
      except: pass
    i+=1
  return out
def ttf(path,idx=0,size=16,dy=-1,chars=None):
  f=ImageFont.truetype(path,size,index=idx); out={}
  for ch in chars:
    im=Image.new('L',(16,16),0); d=ImageDraw.Draw(im); d.fontmode='1'
    d.text((0,dy),ch,font=f,fill=255); out[ch]=(np.array(im)>127).astype(float)
  return out
