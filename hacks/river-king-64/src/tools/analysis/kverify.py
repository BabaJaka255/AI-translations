# score every kanji in ktable against its claimed char; print lowest
import numpy as np, sys, pickle, json
sys.path.insert(0,'tools/analysis')
import n64font
from kref import *
from scipy.ndimage import gaussian_filter
K=pickle.load(open('tables/ktable.pkl','rb'))
chars=sorted(set(K.values()))
refs=[bdf('work/k16.bdf'),ttf('/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf',chars=chars)]
def norm(a,s=0.8):
  g=gaussian_filter(a,s); g=g-g.mean(); n=np.linalg.norm(g); return (g/n if n else g).ravel()
def crop(a):
  ys,xs=np.nonzero(a)
  if len(ys)==0: return np.zeros((16,16))
  c=a[ys.min():ys.max()+1, xs.min():xs.max()+1]
  im=Image.fromarray((c*255).astype('uint8')).resize((16,16),Image.BILINEAR)
  return np.array(im)/255.
fx=json.load(open('tables/kfix.json'))
sc=[]
for i,c in K.items():
  g=norm(crop(np.array(n64font.glyph(i,True),float)))
  s=max(float(g@norm(crop(r[c]))) for r in refs if c in r) if any(c in r for r in refs) else -1
  sc.append((s,i,c,'%03X'%i in fx))
sc.sort()
pickle.dump(sc,open('work/kverify.pkl','wb'))
for s,i,c,f in sc[:int(sys.argv[1]) if len(sys.argv)>1 else 60]: print('%.3f %03X %s %s'%(s,i,c,'fix' if f else ''))
