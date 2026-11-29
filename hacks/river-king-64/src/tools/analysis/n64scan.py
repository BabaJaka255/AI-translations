# find text runs (00-bounded) not covered by the reference-based dump
import sys,json,glob,re,pickle
sys.path.insert(0,'tools/analysis')
exec(open('tools/analysis/n64strings.py').read().split('def pairs')[0])
from n64tbl import dec
cov=[]
for f in glob.glob('script/*.json'):
  for e in json.load(open(f))['entries']:
    o=int(e['offset'],16); cov.append((o,o+e['length']))
cov.sort()
import bisect
starts=[a for a,b in cov]
def covered(o):
  i=bisect.bisect_right(starts,o)-1
  return i>=0 and cov[i][0]<=o<cov[i][1]
HIRA=re.compile(r'[ぁ-ん]{2,}');KAN=re.compile(r'[一-龯々]')
out=[]
for name,a,b,ram in SEGS:
  o=a
  while o<b:
    if R[o-1]==0 and R[o]!=0 and not covered(o):
      L=valid_text(o,b)
      if L and L>=3:
        t=dec(R,o,o+L-1).replace('\n','<br>')
        tt=t.replace('<br>','')
        good=(HIRA.search(tt) or len(KAN.findall(tt))>=2 or re.search(r'[ァ-ヴ]{3,}',tt)) and not re.search(r'\[',tt)
        if good: out.append((name,o,L,t)); o+=L; continue
    o+=1
pickle.dump(out,open('work/unref.pkl','wb'))
import collections
print(len(out),collections.Counter(x[0] for x in out))
for x in out[:60]: print(x[0],hex(x[1]),x[2],x[3][:50])
