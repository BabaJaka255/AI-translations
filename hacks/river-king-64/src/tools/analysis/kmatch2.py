import numpy as np, sys, pickle
sys.path.insert(0,'tools/analysis')
import n64font
from scipy.ndimage import gaussian_filter
from kref import *
refs={}
refs['shn']=bdf('work/k16.bdf')
chars=list(refs['shn'])
refs['ipa']=ttf('/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf',chars=chars)
from PIL import ImageFont
def ttf2(path,idx,size):
  f=ImageFont.truetype(path,size,index=idx); out={}
  for ch in chars:
    im=Image.new('L',(16,16),0); d=ImageDraw.Draw(im); d.fontmode='1'
    d.text((0,-2),ch,font=f,fill=255); out[ch]=(np.array(im)>127).astype(float)
  return out
refs['noto']=ttf2('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',0,15)
def norm(a,s=0.8):
  g=gaussian_filter(a,s); g=g-g.mean(); n=np.linalg.norm(g); return g/n if n else g
def crop(a):
  ys,xs=np.nonzero(a)
  if len(ys)==0: return np.zeros((16,16))
  c=a[ys.min():ys.max()+1, xs.min():xs.max()+1]
  from PIL import Image
  im=Image.fromarray((c*255).astype('uint8')).resize((16,16),Image.BILINEAR)
  return np.array(im)/255.
R={k:np.stack([norm(crop(v[c])) for c in chars]).reshape(len(chars),-1) for k,v in refs.items()}
res={}
for i in range(0x520):
  g=np.array(n64font.glyph(i,True),float)
  if g.sum()==0: res[i]=None; continue
  v=norm(crop(g)).reshape(-1)
  sc=np.max(np.stack([R[k]@v for k in R]),axis=0)
  top=np.argsort(-sc)[:6]
  res[i]=[(chars[t],float(sc[t])) for t in top]
pickle.dump(res,open('work/kmatch2.pkl','wb'))
print(''.join(v[0][0] if v else '_' for k,v in sorted(res.items())[:256]))
print(np.percentile([v[0][1] for v in res.values() if v],[5,25,50]))
# combined with centered method
from scipy.ndimage import shift as shf
def prep(a):
  ys,xs=np.nonzero(a)
  if len(ys)==0: return a
  cy=(ys.min()+ys.max())/2; cx=(xs.min()+xs.max())/2
  a=shf(a,(7.5-cy,7.5-cx),order=0)
  return norm(a,1.0)
R2={k:np.stack([prep(v[c]) for c in chars]).reshape(len(chars),-1) for k,v in refs.items()}
res3={}
for i in range(0x520):
  g=np.array(n64font.glyph(i,True),float)
  if g.sum()==0: res3[i]=None; continue
  v=norm(crop(g)).reshape(-1); v2=prep(g).reshape(-1)
  sc=np.max(np.stack([R[k]@v+R2[k]@v2 for k in R]),axis=0)/2
  top=np.argsort(-sc)[:6]
  res3[i]=[(chars[t],float(sc[t])) for t in top]
pickle.dump(res3,open('work/kmatch3.pkl','wb'))
print(''.join(v[0][0] if v else '_' for k,v in sorted(res3.items())[:256]))
