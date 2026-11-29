# language-model check of the kanji table: visual top-N candidates x mecab cost over all occurrences
import numpy as np, sys, pickle, json, glob
sys.path.insert(0,'tools/analysis')
import n64font, MeCab
from kref import *
from scipy.ndimage import gaussian_filter
from n64tbl import S
K=pickle.load(open('tables/ktable.pkl','rb'))
shn=bdf('work/k16.bdf')
chars=[c for c in shn if '一'<=c<='鿿']
ipa=ttf('/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf',chars=chars)
def norm(a,s=0.8):
  g=gaussian_filter(a,s); g=g-g.mean(); n=np.linalg.norm(g); return (g/n if n else g).ravel()
def crop(a):
  ys,xs=np.nonzero(a)
  if len(ys)==0: return np.zeros((16,16))
  c=a[ys.min():ys.max()+1, xs.min():xs.max()+1]
  im=Image.fromarray((c*255).astype('uint8')).resize((16,16),Image.BILINEAR)
  return np.array(im)/255.
RS=np.stack([norm(crop(shn[c])) for c in chars]); RI=np.stack([norm(crop(ipa[c])) for c in chars])
N=int(sys.argv[1]) if len(sys.argv)>1 else 20
cand={}
for i in K:
  g=norm(crop(np.array(n64font.glyph(i,True),float)))
  s=np.maximum(RS@g,RI@g); top=np.argsort(-s)[:N]
  cand[i]=[chars[j] for j in top]
R=open('rom/original.z64','rb').read()
lines=[]  # list of [(ch,kidx)]
for f in glob.glob('script/*.json'):
  for e in json.load(open(f))['entries']:
    if e['notes'].startswith('SKIP'): continue
    o=int(e['offset'],16); end=o+e['length']-1; cur=[]
    while o<end:
      c=R[o]
      if 0xf0<=c<=0xf5: cur.append((K[((c-0xf0)<<8)|R[o+1]],((c-0xf0)<<8)|R[o+1])); o+=2; continue
      if c in (0,1,2,6,9):
        if cur: lines.append(cur); cur=[]
      else: cur.append((S.get(c,'?'),None))
      o+=1
    if cur: lines.append(cur)
t=MeCab.Tagger('-r /etc/mecabrc -d /var/lib/mecab/dic/debian')
def cost(s):
  n=t.parseToNode(s); last=n
  while n: last=n; n=n.next
  return last.cost
occ={}
for li,l in enumerate(lines):
  for ch,k in l:
    if k is not None: occ.setdefault(k,set()).add(li)
res=[]
for k,lis in occ.items():
  base=[cost(''.join(c for c,_ in lines[li])) for li in lis]
  best=None
  for cnd in cand[k]:
    if cnd==K[k]: continue
    cs=[cost(''.join(cnd if kk==k else c for c,kk in lines[li])) for li in lis]
    d=sum(b-c for b,c in zip(base,cs)); wins=sum(1 for b,c in zip(base,cs) if c<b)
    if best is None or d>best[0]: best=(d,cnd,wins,len(lis))
  if best and best[0]>0: res.append((best[0]/len(lis),k,K[k],best[1],best[2],best[3],cand[k].index(best[1])))
res.sort(reverse=True)
pickle.dump(res,open('work/klm.pkl','wb'))
for r in res[:150]:
  print('%7.0f %03X %s->%s wins %d/%d rank %d'%r)
